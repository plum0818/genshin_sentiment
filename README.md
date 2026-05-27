# 🎮 基于 LLM 情感分析的游戏角色口碑评估系统

使用通义千问（qwen-turbo）对米游社原神角色相关评论进行情感分析，输出受欢迎度排行与可视化报告。

## 功能模块

| 步骤 | 模块 | 功能 |
|------|------|------|
| 1 | **爬虫** | 爬取米游社原神板块各角色帖子评论 |
| 2 | **清洗** | 去重、过滤短评论、文本标准化（保留率约 82%） |
| 3 | **分析** | 通义千问 API + 异步批量处理，输出好感分(0-10) + 情感标签 |
| 4 | **评分** | 加权公式：好感均值×0.5 + 高好感占比×0.3 + 热度×0.2 |
| 5 | **可视化** | Pyecharts 交互式 HTML 报告（排行柱状图 + 雷达图 + 散点图） |

## 快速开始

### 1. 环境准备

```bash
# 创建 conda 环境
conda create -n genshin_sentiment python=3.10 -y
conda activate genshin_sentiment

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置 API Key（可选）

```bash
# 方式一：环境变量
export QWEN_API_KEY="your_dashscope_api_key"

# 方式二：在项目根目录创建 .env 文件
echo "QWEN_API_KEY=your_dashscope_api_key" > .env
```

> 未配置 API Key 时会自动使用规则兜底分析，精度较低但可跑通完整流程。

### 3. 运行

```bash
# 完整流程（使用模拟数据，无需爬虫）
python run.py all --mock

# 完整流程（真实爬取米游社）
python run.py all

# 分步执行
python run.py scrape     # 仅爬取
python run.py clean      # 仅清洗
python run.py analyze    # 仅情感分析
python run.py score      # 仅评分排行
python run.py visualize  # 仅生成可视化报告
```

### 4. 查看报告

打开 `output/genshin_sentiment_report.html` 即可查看交互式可视化结果。

## 技术栈

| 技术 | 用途 |
|------|------|
| Requests / BeautifulSoup | 网页爬虫 |
| Pandas | 数据清洗与聚合分析 |
| asyncio / aiohttp | 异步 API 调用（吞吐提升约 3 倍） |
| 通义千问 qwen-turbo | LLM 情感分类 |
| Pyecharts | 交互式可视化 |
| Python-dotenv | 环境变量管理 |

## 项目结构

```
genshin_sentiment/
├── run.py              # 主入口
├── config.py           # 全局配置
├── characters.py       # 角色数据
├── scraper.py          # 米游社爬虫
├── cleaner.py          # 数据清洗
├── analyzer.py         # 情感分析（LLM + 规则兜底）
├── scorer.py           # 综合评分
├── visualizer.py       # Pyecharts 可视化
├── requirements.txt    # 依赖清单
├── data/
│   ├── raw/            # 原始评论 CSV
│   └── cleaned/        # 清洗/分析后 CSV
└── output/             # HTML 报告
```

## 评分公式

```
综合评分 = 0.50 × 归一化好感均值 + 0.30 × 归一化高好感占比 + 0.20 × 归一化评论热度
```

- **好感均值**: 该角色所有评论的好感分（0-10）平均值
- **高好感占比**: 好感分 ≥ 7 的评论占比
- **评论热度**: 评论数量（对数缩放后 Min-Max 归一化）
