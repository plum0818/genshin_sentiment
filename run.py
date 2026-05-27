#!/usr/bin/env python
"""主入口 — 一键运行完整评估流程"""

import argparse
import sys
from pathlib import Path

import pandas as pd

from config import CLEANED_DIR, OUTPUT_DIR, RAW_DIR
from dotenv import load_dotenv

# 加载 .env 文件（可选）
load_dotenv(Path(__file__).parent / ".env")


def step_scrape(mock: bool = False) -> Path:
    """步骤 1: 爬取评论"""
    print("\n" + "=" * 60)
    print("Step 1/5: 爬取米游社评论")
    print("=" * 60)

    from scraper import MiyousheScraper

    scraper = MiyousheScraper()
    return scraper.scrape_all(direct_mock=mock)


def step_clean(raw_path: str | Path | None = None) -> Path:
    """步骤 2: 数据清洗"""
    print("\n" + "=" * 60)
    print("Step 2/5: 数据清洗")
    print("=" * 60)

    from cleaner import DataCleaner

    if raw_path is None:
        csv_files = sorted(RAW_DIR.glob("*.csv"))
        if not csv_files:
            print("⚠ 未找到原始数据，请先运行 scrape 步骤或指定文件路径")
            sys.exit(1)
        raw_path = csv_files[-1]

    cleaner = DataCleaner()
    return cleaner.clean(raw_path)


def step_analyze(cleaned_path: str | Path | None = None) -> Path:
    """步骤 3: 情感分析"""
    print("\n" + "=" * 60)
    print("Step 3/5: LLM 情感分析")
    print("=" * 60)

    from analyzer import SentimentAnalyzer

    if cleaned_path is None:
        csv_files = sorted(CLEANED_DIR.glob("*cleaned.csv"))
        if not csv_files:
            print("⚠ 未找到清洗后数据，请先运行 clean 步骤或指定文件路径")
            sys.exit(1)
        cleaned_path = csv_files[-1]

    analyzer = SentimentAnalyzer()
    return analyzer.analyze(cleaned_path)


def step_score(analyzed_path: str | Path | None = None) -> pd.DataFrame:
    """步骤 4: 综合评分"""
    print("\n" + "=" * 60)
    print("Step 4/5: 角色综合评分")
    print("=" * 60)

    from scorer import PopularityScorer

    if analyzed_path is None:
        csv_files = sorted(CLEANED_DIR.glob("*analyzed.csv"))
        if not csv_files:
            print("⚠ 未找到情感分析结果，请先运行 analyze 步骤或指定文件路径")
            sys.exit(1)
        analyzed_path = csv_files[-1]

    df = pd.read_csv(analyzed_path, encoding="utf-8-sig")
    scorer = PopularityScorer()
    stats = scorer.calculate(df)
    scorer.save(stats, CLEANED_DIR)
    return stats


def step_visualize(stats: pd.DataFrame | None = None, analyzed_path: str | Path | None = None):
    """步骤 5: 可视化"""
    print("\n" + "=" * 60)
    print("Step 5/5: 生成可视化报告")
    print("=" * 60)

    from visualizer import Visualizer

    # 读取分析数据
    df = None
    if analyzed_path is None:
        csv_files = sorted(CLEANED_DIR.glob("*analyzed.csv"))
        if csv_files:
            df = pd.read_csv(csv_files[-1], encoding="utf-8-sig")
    else:
        df = pd.read_csv(analyzed_path, encoding="utf-8-sig")

    # 读取评分数据
    if stats is None:
        stats_files = sorted(CLEANED_DIR.glob("*ranking.csv"))
        if stats_files:
            stats = pd.read_csv(stats_files[-1], encoding="utf-8-sig")
        else:
            print("⚠ 未找到评分数据，请先运行 score 步骤")
            sys.exit(1)

    viz = Visualizer()
    report_path = viz.generate_report(analyzed_df=df, stats=stats)
    return report_path


def run_all(mock: bool = False):
    """执行完整流程"""
    raw_path = step_scrape(mock=mock)
    cleaned_path = step_clean(raw_path)
    analyzed_path = step_analyze(cleaned_path)
    stats = step_score(analyzed_path)
    report_path = step_visualize(stats, analyzed_path)

    print("\n" + "=" * 60)
    print("🎉 完整流程执行完毕！")
    print(f"   原始评论: {raw_path}")
    print(f"   清洗后:   {cleaned_path}")
    print(f"   分析结果: {analyzed_path}")
    print(f"   评分排行: {CLEANED_DIR / 'character_ranking.csv'}")
    print(f"   可视化:   {report_path}")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="基于 LLM 情感分析的游戏角色口碑评估系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python run.py all                  # 完整流程
  python run.py scrape               # 仅爬取
  python run.py clean                # 仅清洗（使用最新的原始数据）
  python run.py analyze              # 仅情感分析
  python run.py score                # 仅评分排行
  python run.py visualize            # 仅生成可视化报告
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # all
    parser_all = subparsers.add_parser("all", help="执行完整流程")
    parser_all.add_argument(
        "--mock",
        action="store_true",
        help="使用模拟数据（不爬取真实数据）",
    )

    # scrape
    parser_scrape = subparsers.add_parser("scrape", help="爬取米游社评论")
    parser_scrape.add_argument("--mock", action="store_true", help="生成模拟数据代替真实爬取")

    # clean
    subparsers.add_parser("clean", help="清洗数据")

    # analyze
    subparsers.add_parser("analyze", help="情感分析")

    # score
    subparsers.add_parser("score", help="综合评分")

    # visualize
    subparsers.add_parser("visualize", help="生成可视化报告")

    args = parser.parse_args()

    if args.command == "all":
        run_all(mock=getattr(args, "mock", False))
    elif args.command == "scrape":
        step_scrape(mock=getattr(args, "mock", False))
    elif args.command == "clean":
        step_clean()
    elif args.command == "analyze":
        step_analyze()
    elif args.command == "score":
        step_score()
    elif args.command == "visualize":
        step_visualize()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
