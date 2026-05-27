"""数据清洗模块"""

import re
from pathlib import Path

import pandas as pd

from config import CLEANED_DIR, MIN_COMMENT_LENGTH


class DataCleaner:
    """对爬取到的原始评论进行清洗"""

    @staticmethod
    def remove_duplicates(df: pd.DataFrame, subset: list[str] | None = None) -> pd.DataFrame:
        """去除重复评论"""
        before = len(df)
        cols = subset or ["character", "comment"]
        df = df.drop_duplicates(subset=cols, keep="first")
        print(f"  去重: {before} → {len(df)}（移除 {before - len(df)} 条）")
        return df

    @staticmethod
    def filter_short(df: pd.DataFrame, min_len: int = MIN_COMMENT_LENGTH) -> pd.DataFrame:
        """过滤字数过少的无效内容"""
        before = len(df)
        df = df[df["comment"].str.len() >= min_len]
        print(f"  过滤短评论(≥{min_len}字): {before} → {len(df)}（移除 {before - len(df)} 条）")
        return df

    @staticmethod
    def clean_text(df: pd.DataFrame) -> pd.DataFrame:
        """清洗评论文本：去空格、统一编码、去特殊字符"""
        def _clean(text: str) -> str:
            if not isinstance(text, str):
                return ""
            text = text.strip()
            # 去除 HTML 标签
            text = re.sub(r"<[^>]+>", "", text)
            # 去除多余空白
            text = re.sub(r"\s+", " ", text)
            # 去除纯表情/符号评论
            text = re.sub(r"^[😂😊😭😍👍❤️🌟✨🔥💯\U0001F300-\U0001F9FF]+$", "", text)
            # 去除纯标点
            if re.match(r"^[，。！？、；：""''（）【】《》\.\!\?\s,，\s]+$", text):
                return ""
            return text.strip()

        df["comment"] = df["comment"].apply(_clean)
        before = len(df)
        df = df[df["comment"] != ""]
        print(f"  文本清洗: {before} → {len(df)}（移除 {before - len(df)} 条无效内容）")
        return df

    @staticmethod
    def uniform_encoding(df: pd.DataFrame) -> pd.DataFrame:
        """统一编码格式（强制 UTF-8）"""
        df["comment"] = df["comment"].apply(
            lambda x: x.encode("utf-8", errors="ignore").decode("utf-8") if isinstance(x, str) else x
        )
        return df

    def clean(self, input_path: str | Path) -> Path:
        """完整清洗流程"""
        print(f"\n{'='*50}")
        print(f"开始清洗数据: {input_path}")

        df = pd.read_csv(input_path, encoding="utf-8-sig")
        print(f"原始数据: {len(df)} 条评论")

        df = self.uniform_encoding(df)
        df = self.remove_duplicates(df)
        df = self.filter_short(df)
        df = self.clean_text(df)

        # 重置索引
        df = df.reset_index(drop=True)

        ratio = len(df) / pd.read_csv(input_path, encoding="utf-8-sig").shape[0]
        print(f"\n✓ 清洗完成！{len(df)} 条有效评论（占比 {ratio:.1%}）")

        out_name = Path(input_path).stem.replace("raw", "cleaned") + "_cleaned.csv"
        out_path = CLEANED_DIR / out_name
        df.to_csv(out_path, index=False, encoding="utf-8-sig")
        print(f"  已保存 → {out_path}")
        return out_path


if __name__ == "__main__":
    import glob
    files = list(RAW_DIR.glob("*.csv"))
    if files:
        cleaner = DataCleaner()
        cleaner.clean(files[-1])
    else:
        print("未找到原始数据文件，请先运行 scraper.py")
