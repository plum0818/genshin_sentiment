"""全局配置"""

import os
from pathlib import Path

# ─── 项目路径 ───────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CLEANED_DIR = DATA_DIR / "cleaned"
OUTPUT_DIR = PROJECT_ROOT / "output"

for d in [DATA_DIR, RAW_DIR, CLEANED_DIR, OUTPUT_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ─── 通义千问 API ──────────────────────────────────────────
QWEN_API_KEY = os.getenv("QWEN_API_KEY", "")
QWEN_MODEL = "qwen-turbo"
QWEN_API_URL = (
    "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"
)

# ─── 爬虫配置 ───────────────────────────────────────────────
CRAWL_DELAY = 1.5            # 请求间隔（秒）
SEARCH_PAGE_SIZE = 20        # 每次搜索返回帖子数
MAX_POSTS_PER_CHAR = 5       # 每个角色最多抓取的帖子数
MAX_COMMENTS_PER_POST = 30   # 每个帖子最多抓取的评论数
MAX_TOTAL_COMMENTS = 400     # 每个角色最多总评论数
REQUEST_TIMEOUT = 15         # 请求超时（秒）

# 米游社 API
MIYOUSHE_BASE = "https://bbs-api.miyoushe.com"
FORUM_ID_YS = 49             # 原神 forum_id

# ─── 数据分析配置 ───────────────────────────────────────────
MIN_COMMENT_LENGTH = 5       # 最短有效评论字数
POSITIVE_THRESHOLD = 7       # 好感分 >= 此值视为"高好感"

# 综合评分权重：平均好感分 / 高好感占比 / 评论热度
SCORE_WEIGHTS = {
    "avg_sentiment": 0.50,
    "positive_ratio": 0.30,
    "heat": 0.20,
}
