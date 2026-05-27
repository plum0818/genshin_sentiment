"""情感分析模块 — 调用通义千问 API 进行情感分类"""

import asyncio
import json
import random
import re
from pathlib import Path

import aiohttp
import pandas as pd
from tqdm.asyncio import tqdm_asyncio

from config import CLEANED_DIR, QWEN_API_KEY, QWEN_API_URL, QWEN_MODEL


# ── Prompt 模板 ──────────────────────────────────────────────

SYSTEM_PROMPT = """你是一个专业的游戏评论情感分析助手。
请对用户提供的关于原神角色的评论进行情感分析。
严格按照 JSON 格式输出，不要包含任何额外文字。"""

USER_PROMPT_TEMPLATE = """对以下关于原神角色"{character}"的评论进行情感分析：

评论：{comment}

请返回严格 JSON 格式（只返回 JSON，不要其他内容）：
{{
  "score": <0-10 的整数，0=非常负面，5=中性，10=非常正面>,
  "sentiment": "<正面|中性|负面>",
  "reason": "<一句话分析>"
}}"""


# ── 规则兜底分析器（API 不可用时使用）────────────────────────

def _rule_based_analyze(comment: str) -> dict:
    """基于关键词匹配的兜底情感分析"""
    positive_words = [
        "喜欢", "好", "爱", "棒", "强", "好看", "可爱", "帅", "美", "厉害",
        "精彩", "完美", "优秀", "好评", "推荐", "值得", "开心", "快乐",
        "感动", "不错", "好用", "好看", "优雅", "绝了", "太强", "无敌",
        "yyds", "永远的神", "天下第一", "必抽", "必练", "最爱",
    ]
    negative_words = [
        "不喜欢", "讨厌", "不好", "差", "弱", "垃圾", "不行", "难看",
        "恶心", "烦", "无聊", "失望", "太差", "糟糕", "有病", "无语",
        "没用", "废物", "太弱", "下毒", "削弱", "坑", "骗钱", "退游",
    ]

    comment_lower = comment.lower()
    pos_count = sum(1 for w in positive_words if w in comment_lower)
    neg_count = sum(1 for w in negative_words if w in comment_lower)

    # 情感极性
    if pos_count > neg_count:
        sentiment = "正面"
        raw_score = 5 + min(pos_count - neg_count, 5)
    elif neg_count > pos_count:
        sentiment = "负面"
        raw_score = 5 - min(neg_count - pos_count, 5)
    else:
        sentiment = "中性"
        raw_score = 5

    # 极端情况
    if neg_count >= 3:
        raw_score = min(raw_score, 2)
        sentiment = "负面"
    if pos_count >= 3:
        raw_score = max(raw_score, 8)
        sentiment = "正面"

    return {
        "score": max(0, min(10, raw_score)),
        "sentiment": sentiment,
        "reason": "规则匹配分析",
    }


# ── API 分析器 ──────────────────────────────────────────────

class SentimentAnalyzer:
    """调用通义千问 API 进行情感分析"""

    def __init__(self, api_key: str = QWEN_API_KEY, batch_size: int = 10):
        self.api_key = api_key or QWEN_API_KEY
        self.batch_size = batch_size
        self.use_api = bool(self.api_key)

        if not self.use_api:
            print("⚠ 未设置 QWEN_API_KEY，将使用规则兜底分析（精度较低）")
            print("  设置方法: export QWEN_API_KEY=your_key 或写入 .env 文件")

    async def _call_qwen(self, session: aiohttp.ClientSession, comment: str, character: str) -> dict:
        """调用通义千问 API 分析单条评论（无 key 时直接走规则兜底）"""
        if not self.use_api:
            return _rule_based_analyze(comment)

        prompt = USER_PROMPT_TEMPLATE.format(character=character, comment=comment[:200])

        payload = {
            "model": QWEN_MODEL,
            "input": {
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ]
            },
            "parameters": {
                "result_format": "message",
                "temperature": 0.1,
                "max_tokens": 150,
            },
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with session.post(
                QWEN_API_URL, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    print(f"  ⚠ API {resp.status}: {text[:100]}")
                    return _rule_based_analyze(comment)

                result = await resp.json()
                output = (
                    result.get("output", {})
                    .get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                )
                return self._parse_response(output, comment)
        except (asyncio.TimeoutError, aiohttp.ClientError, json.JSONDecodeError) as e:
            print(f"  ⚠ API 调用异常: {type(e).__name__}")
            return _rule_based_analyze(comment)
        except Exception as e:
            print(f"  ⚠ 未知异常: {e}")
            return _rule_based_analyze(comment)

    @staticmethod
    def _parse_response(raw: str, comment: str) -> dict:
        """从 API 返回中解析 JSON"""
        # 尝试提取 JSON 块
        match = re.search(r"\{[^{}]*\"score\"[^{}]*\}", raw, re.DOTALL)
        if match:
            try:
                result = json.loads(match.group())
                score = int(result.get("score", 5))
                sentiment = result.get("sentiment", "中性")
                reason = result.get("reason", "")
                return {
                    "score": max(0, min(10, score)),
                    "sentiment": sentiment if sentiment in ("正面", "中性", "负面") else "中性",
                    "reason": reason,
                }
            except (json.JSONDecodeError, ValueError, KeyError):
                pass
        return _rule_based_analyze(comment)

    async def analyze_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        """批量异步分析评论"""
        print(f"\n开始情感分析，共 {len(df)} 条评论（batch_size={self.batch_size}）")

        results = []
        connector = aiohttp.TCPConnector(limit=min(self.batch_size, 20))

        async with aiohttp.ClientSession(connector=connector) as session:
            tasks = []
            for _, row in df.iterrows():
                task = self._call_qwen(session, str(row["comment"]), str(row.get("character", "")))
                tasks.append(task)

            # 分批处理显示进度
            for i in range(0, len(tasks), self.batch_size):
                batch = tasks[i : i + self.batch_size]
                batch_results = await tqdm_asyncio.gather(
                    *batch,
                    desc=f"分析进度 ({i//self.batch_size + 1}/{(len(tasks)-1)//self.batch_size + 1})",
                    unit="条",
                )
                results.extend(batch_results)

        # 装配结果
        df["score"] = [r["score"] for r in results]
        df["sentiment"] = [r["sentiment"] for r in results]
        df["reason"] = [r.get("reason", "") for r in results]

        # 统计
        pos = (df["score"] >= 7).sum()
        neu = ((df["score"] >= 4) & (df["score"] <= 6)).sum()
        neg = (df["score"] <= 3).sum()
        avg_score = df["score"].mean()
        print(f"\n✓ 分析完成！平均好感分: {avg_score:.2f}")
        print(f"  正面({pos}) / 中性({neu}) / 负面({neg})")

        return df

    def analyze(self, input_path: str | Path) -> Path:
        """同步入口（实际内部使用异步执行）"""
        df = pd.read_csv(input_path, encoding="utf-8-sig")
        df = asyncio.run(self.analyze_batch(df))

        stem = Path(input_path).stem
        if "_analyzed" not in stem:
            out_name = stem.replace("cleaned", "analyzed") + ".csv"
        else:
            out_name = stem + ".csv"
        out_path = CLEANED_DIR / out_name
        df.to_csv(out_path, index=False, encoding="utf-8-sig")
        print(f"  已保存 → {out_path}")
        return out_path


if __name__ == "__main__":
    import glob
    files = list(CLEANED_DIR.glob("*cleaned.csv"))
    if files:
        analyzer = SentimentAnalyzer()
        analyzer.analyze(files[-1])
    else:
        print("未找到清洗后数据，请先运行 cleaner.py")
