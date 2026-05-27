"""米游社评论爬虫模块"""

import csv
import json
import random
import time
from datetime import datetime
from pathlib import Path

import requests
from fake_useragent import UserAgent
from tqdm import tqdm

from characters import CHARACTERS
from config import (
    CRAWL_DELAY,
    FORUM_ID_YS,
    MAX_COMMENTS_PER_POST,
    MAX_POSTS_PER_CHAR,
    MAX_TOTAL_COMMENTS,
    MIYOUSHE_BASE,
    RAW_DIR,
    REQUEST_TIMEOUT,
    SEARCH_PAGE_SIZE,
)

ua = UserAgent(browsers=["chrome", "safari"], os=["windows", "android"])


class MiyousheScraper:
    """米游社原神板块评论爬虫"""

    def __init__(self, delay: float = CRAWL_DELAY):
        self.session = requests.Session()
        self.delay = delay
        self.session.headers.update(self._base_headers())

    @staticmethod
    def _base_headers() -> dict:
        return {
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Origin": "https://www.miyoushe.com",
            "Referer": "https://www.miyoushe.com/ys/",
            "x-requested-with": "XMLHttpRequest",
        }

    def _random_ua(self):
        try:
            return ua.random
        except Exception:
            return (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )

    def _request(self, url: str, params: dict = None) -> dict | None:
        """发送带 UA 轮换和延迟的请求"""
        headers = {"User-Agent": self._random_ua()}
        try:
            time.sleep(self.delay + random.uniform(0, 0.5))
            resp = self.session.get(
                url, params=params, headers=headers, timeout=REQUEST_TIMEOUT
            )
            if resp.status_code != 200:
                print(f"  ⚠ HTTP {resp.status_code} — {url}")
                return None
            data = resp.json()
            if data.get("retcode") != 0:
                print(f"  ⚠ API retcode={data.get('retcode')} — {data.get('message','')}")
                return None
            return data["data"]
        except requests.RequestException as e:
            print(f"  ⚠ 请求异常: {e}")
            return None
        except json.JSONDecodeError:
            print(f"  ⚠ JSON 解析失败: {url}")
            return None

    # ── 公开接口 ──────────────────────────────────────────────

    def search_posts(self, keyword: str, page: int = 1) -> list[dict]:
        """搜索角色相关帖子"""
        url = f"{MIYOUSHE_BASE}/post/wapi/searchPosts"
        params = {
            "keyword": keyword,
            "page_size": SEARCH_PAGE_SIZE,
            "page_num": page,
            "forum_id": FORUM_ID_YS,
        }
        data = self._request(url, params)
        if not data:
            return []
        return data.get("posts", [])

    def get_comments(self, post_id: str, page: int = 1) -> list[dict]:
        """获取帖子评论"""
        url = f"{MIYOUSHE_BASE}/post/wapi/getPostReplies"
        params = {
            "post_id": post_id,
            "page_size": MAX_COMMENTS_PER_POST,
            "page_num": page,
        }
        data = self._request(url, params)
        if not data:
            return []
        return data.get("replies", [])

    def scrape_character(self, char_name: str) -> list[dict]:
        """爬取单个角色的评论"""
        comments = []
        # 搜索帖子
        posts = self.search_posts(char_name)
        if not posts:
            print(f"  ⚠ 未搜到 \"{char_name}\" 相关帖子")
            return comments

        for post in posts[:MAX_POSTS_PER_CHAR]:
            post_data = post.get("post", {})
            post_id = post_data.get("post_id")
            if not post_id:
                continue

            # 爬帖子下的评论
            page = 1
            while len(comments) < MAX_TOTAL_COMMENTS:
                replies = self.get_comments(post_id, page)
                if not replies:
                    break
                for reply in replies:
                    content = (reply.get("reply", {}) or reply).get("content", "")
                    if not content:
                        content = (reply.get("reply", {}) or reply).get("text", "")
                    if not content:
                        continue
                    comments.append({
                        "character": char_name,
                        "comment": content.strip(),
                        "post_id": post_id,
                        "like_num": reply.get("like_num", 0),
                        "created_at": reply.get("created_at", ""),
                        "source": "miyoushe",
                    })
                    if len(comments) >= MAX_TOTAL_COMMENTS:
                        break
                if len(replies) < MAX_COMMENTS_PER_POST:
                    break
                page += 1

        return comments

    def scrape_all(self, direct_mock: bool = False) -> Path:
        """爬取所有角色评论并保存为 CSV

        Args:
            direct_mock: 直接生成模拟数据，跳过真实爬取
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = RAW_DIR / f"miyoushe_comments_{timestamp}.csv"

        if direct_mock:
            return self._generate_mock_data(out_path)

        all_comments = []
        print(f"开始爬取 {len(CHARACTERS)} 个角色的评论……")
        for char in tqdm(CHARACTERS, desc="爬取进度"):
            comments = self.scrape_character(char)
            all_comments.extend(comments)
            if comments:
                print(f"  ✓ {char}: 获取 {len(comments)} 条评论")
            time.sleep(self.delay)

        if not all_comments:
            print("⚠ 未获取到任何评论，将生成模拟数据")
            return self._generate_mock_data(out_path)

        fieldnames = ["character", "comment", "post_id", "like_num", "created_at", "source"]
        with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(all_comments)

        print(f"\n✓ 爬取完成！共 {len(all_comments)} 条评论 → {out_path}")
        return out_path

    # ── 模拟数据 ──────────────────────────────────────────────

    def _generate_mock_data(self, out_path: Path) -> Path:
        """当无法连接米游社时，生成模拟评论数据用于演示"""
        import pandas as pd

        mock_comments = {
            "胡桃": [
                "胡桃真是可爱又迷人，每次出场都让人开心！",
                "胡桃的传说任务做得太好了，性格很讨喜",
                "堂主yyds，虽然强度一般但人设满分",
                "不太喜欢胡桃的性格，觉得有点过头了",
                "胡桃的PV做得太好了，循环看了好多遍",
            ],
            "钟离": [
                "钟离先生太帅了，岩王帝君名不虚传",
                "钟离的盾太厚了，大世界横着走",
                "剧情里的钟离给人一种很可靠的感觉",
                "钟离是我第一个五星，永远的神辅助",
                "觉得钟离的伤害有点低，不过辅助确实强",
            ],
            "雷电将军": [
                "雷电将军的二刀流太帅了，压迫感十足",
                "将军大人天下第一！无想的一刀太帅了",
                "剧情里雷电将军的塑造很有深度",
                "雷神国家队太强了，深渊常驻成员",
                "不太喜欢雷电将军的人设，觉得太霸道了",
            ],
            "纳西妲": [
                "纳西妲太可爱了，草神天下第一",
                "草神的智慧真的让人佩服，剧情超棒",
                "纳西妲的配音和形象都很治愈",
                "作为草神强度很在线，拍照技能也很有趣",
                "知识就是力量，纳西妲的角色设计很有创意",
            ],
            "芙宁娜": [
                "芙宁娜的舞蹈动作太优雅了，水神气质拉满",
                "芙宁娜芙宁娜我爱你！剧情里的表现太棒了",
                "芙芙可爱又强大，是我最爱的角色之一",
                "芙宁娜的治疗机制很有意思，强度也很高",
                "水神的双重人格设定很有深度，非常喜欢",
            ],
        }

        rows = []
        for char, comments in mock_comments.items():
            for comment in comments:
                rows.append({
                    "character": char,
                    "comment": comment,
                    "post_id": "mock",
                    "like_num": random.randint(1, 100),
                    "created_at": "",
                    "source": "mock",
                })

        # 对其他角色生成通用评论
        other_chars = [c for c in CHARACTERS if c not in mock_comments]
        templates = [
            "{c}真的很好用，推荐大家都练一个",
            "刚抽到{c}，感觉手感不错",
            "{c}的剧情表现很棒，很喜欢这个角色",
            "不太会用{c}，感觉操作有点难度",
            "{c}的造型设计真的太精美了",
            "期待{c}的复刻，上次错过了",
            "{c}的强度中规中矩吧，不算特别强",
            "队友说{c}很好用，我准备也练一个",
            "不太喜欢{c}的配色方案",
            "{c}的传说任务真的很感人",
        ]
        sentiments = [
            "喜欢", "还好", "好", "难度", "精美",
            "期待", "中规中矩", "好用", "不太喜欢", "感人",
        ]
        for char in other_chars:
            for templ, sent in zip(templates[:8], sentiments[:8]):
                rows.append({
                    "character": char,
                    "comment": templ.format(c=char),
                    "post_id": "mock",
                    "like_num": random.randint(1, 100),
                    "created_at": "",
                    "source": "mock",
                })

        df = pd.DataFrame(rows)
        df.to_csv(out_path, index=False, encoding="utf-8-sig")
        print(f"\n✓ 模拟数据生成完成！共 {len(df)} 条评论 → {out_path}")
        return out_path


if __name__ == "__main__":
    scraper = MiyousheScraper()
    scraper.scrape_all()
