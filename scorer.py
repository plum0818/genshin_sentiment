"""角色受欢迎度综合评分模块"""

from pathlib import Path

import numpy as np
import pandas as pd

from config import CLEANED_DIR, POSITIVE_THRESHOLD, SCORE_WEIGHTS


class PopularityScorer:
    """基于情感分析结果计算角色综合评分与排名"""

    def __init__(self, weights: dict[str, float] | None = None):
        self.weights = weights or SCORE_WEIGHTS

    @staticmethod
    def _normalize(series: pd.Series) -> pd.Series:
        """Min-Max 归一化到 [0, 10]"""
        if series.max() == series.min():
            return pd.Series([5.0] * len(series), index=series.index)
        return (series - series.min()) / (series.max() - series.min()) * 10

    @staticmethod
    def _log_scale(series: pd.Series) -> pd.Series:
        """对数缩放处理热度数据"""
        return np.log1p(series)

    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算各角色综合评分

        综合评分公式:
            score = α × avg_sentiment_norm + β × positive_ratio_norm + γ × heat_norm

        其中:
        - avg_sentiment: 该角色所有评论的好感分均值
        - positive_ratio: 高好感(score>=7)评论占比
        - heat: 评论数量（取对数后归一化）
        """
        print(f"\n{'='*50}")
        print("计算角色综合评分……")

        # 按角色聚合
        grouped = df.groupby("character")
        stats = grouped.agg(
            avg_score=("score", "mean"),
            comment_count=("score", "count"),
            positive_count=("score", lambda x: (x >= POSITIVE_THRESHOLD).sum()),
        ).reset_index()

        stats["positive_ratio"] = stats["positive_count"] / stats["comment_count"]

        # 热度：对数变换后归一化
        stats["heat_raw"] = self._log_scale(stats["comment_count"])
        stats["heat_norm"] = self._normalize(stats["heat_raw"])

        # 归一化各指标
        stats["avg_score_norm"] = self._normalize(stats["avg_score"])
        stats["positive_ratio_norm"] = self._normalize(stats["positive_ratio"])

        # 加权综合评分
        stats["composite_score"] = (
            self.weights["avg_sentiment"] * stats["avg_score_norm"]
            + self.weights["positive_ratio"] * stats["positive_ratio_norm"]
            + self.weights["heat"] * stats["heat_norm"]
        )

        # 排序
        stats = stats.sort_values("composite_score", ascending=False).reset_index(drop=True)
        stats["rank"] = range(1, len(stats) + 1)

        # 输出排行
        print(f"\n{'='*50}")
        print(f"{'排名':>4} | {'角色':<8} | {'综合评分':>8} | {'好感均值':>8} | {'高好感比':>8} | {'评论数':>6}")
        print("-" * 60)
        for _, row in stats.head(10).iterrows():
            print(
                f"{int(row['rank']):>4} | {row['character']:<8} | "
                f"{row['composite_score']:>8.2f} | {row['avg_score']:>8.2f} | "
                f"{row['positive_ratio']:>7.1%} | {int(row['comment_count']):>6}"
            )
        print("-" * 60)

        return stats

    def save(self, stats: pd.DataFrame, output_dir: str | Path) -> Path:
        """保存评分结果"""
        import os
        from pathlib import Path

        out_path = Path(output_dir) / "character_ranking.csv"
        stats.to_csv(out_path, index=False, encoding="utf-8-sig")
        print(f"\n✓ 评分结果已保存 → {out_path}")
        return out_path


if __name__ == "__main__":
    files = list(CLEANED_DIR.glob("*analyzed.csv"))
    if files:
        df = pd.read_csv(files[-1], encoding="utf-8-sig")
        scorer = PopularityScorer()
        stats = scorer.calculate(df)
        scorer.save(stats, CLEANED_DIR)
    else:
        print("未找到情感分析结果，请先运行 analyzer.py")
