"""可视化模块 — 使用 Pyecharts 生成交互式报告"""

from pathlib import Path

import pandas as pd
from pyecharts import options as opts
from pyecharts.charts import Bar, Radar, Scatter, Page
from pyecharts.commons.utils import JsCode
from pyecharts.globals import ThemeType

from characters import CHARACTER_REGION
from config import CLEANED_DIR, OUTPUT_DIR, POSITIVE_THRESHOLD


class Visualizer:
    """生成交互式可视化报告"""

    def __init__(self, theme: str = ThemeType.LIGHT):
        self.theme = theme

    # ── 图表 1: 好感度排行横向柱状图 ──────────────────────────

    def plot_sentiment_bar(self, stats: pd.DataFrame) -> Bar:
        """角色好感度排行横向柱状图（Top 20）"""
        top20 = stats.head(20)

        bar = (
            Bar(init_opts=opts.InitOpts(theme=self.theme, width="1000px", height="600px"))
            .add_xaxis(top20["character"].tolist()[::-1])
            .add_yaxis(
                "综合评分",
                [round(v, 2) for v in top20["composite_score"].tolist()[::-1]],
                label_opts=opts.LabelOpts(position="right", formatter="{c}"),
                itemstyle_opts=opts.ItemStyleOpts(
                    color=JsCode("""
                        function(params) {
                            var colors = ['#ff6b6b','#feca57','#48dbfb','#ff9ff3','#54a0ff',
                                         '#5f27cd','#01a3a4','#f368e0','#ff6348','#7bed9f'];
                            return colors[params.dataIndex % colors.length];
                        }
                    """)
                ),
            )
            .set_global_opts(
                title_opts=opts.TitleOpts(
                    title="🎮 原神角色好感度综合排行 (Top 20)",
                    subtitle="综合评分 = 0.5×好感均值 + 0.3×高好感占比 + 0.2×评论热度",
                    pos_left="center",
                ),
                xaxis_opts=opts.AxisOpts(
                    name="综合评分",
                    splitline_opts=opts.SplitLineOpts(is_show=True),
                ),
                yaxis_opts=opts.AxisOpts(
                    type_="category",
                    axislabel_opts=opts.LabelOpts(font_size=12),
                ),
                tooltip_opts=opts.TooltipOpts(
                    trigger="axis",
                    formatter="{b}<br/>综合评分: {c}",
                ),
            )
            .reversal_axis()
        )
        return bar

    # ── 图表 2: 情感分布雷达图 ────────────────────────────────

    def plot_sentiment_radar(self, df: pd.DataFrame, stats: pd.DataFrame) -> Radar:
        """分地区角色情感分布雷达图"""
        # 按国家聚合
        def _region_stats(data: pd.DataFrame) -> dict:
            regions = {}
            for char, region in CHARACTER_REGION.items():
                char_data = data[data["character"] == char]
                if len(char_data) < 3:
                    continue
                avg = char_data["score"].mean()
                pos_ratio = (char_data["score"] >= POSITIVE_THRESHOLD).mean()
                regions[region] = regions.get(region, {"count": 0, "avg_scores": [], "pos_ratios": []})
                regions[region]["count"] += 1
                regions[region]["avg_scores"].append(avg)
                regions[region]["pos_ratios"].append(pos_ratio)

            result = {}
            for region, v in regions.items():
                if v["count"] >= 3:
                    result[region] = {
                        "avg_score": sum(v["avg_scores"]) / len(v["avg_scores"]),
                        "pos_ratio": sum(v["pos_ratios"]) / len(v["pos_ratios"]),
                    }
            return result

        region_data = _region_stats(df)
        if not region_data:
            # 兜底: 用 stats 中的 avg_score 数据
            raise ValueError("数据不足以分地区绘制雷达图")

        # 雷达图指标
        indicators = [
            opts.RadarIndicatorItem(name="好感均值", max_=10),
            opts.RadarIndicatorItem(name="高好感占比", max_=1),
        ]

        radar = (
            Radar(init_opts=opts.InitOpts(theme=self.theme, width="800px", height="600px"))
            .add_schema(
                schema=indicators,
                shape="polygon",
                splitarea_opt=opts.SplitAreaOpts(
                    is_show=True, areastyle_opts=opts.AreaStyleOpts(opacity=0.1)
                ),
            )
        )

        colors = ["#5470C6", "#91CC75", "#FAC858", "#EE6666", "#73C0DE"]
        for i, (region, data) in enumerate(sorted(region_data.items())):
            radar.add(
                region,
                [[round(data["avg_score"], 2), round(data["pos_ratio"], 2)]],
                color=colors[i % len(colors)],
                linestyle_opts=opts.LineStyleOpts(width=2),
                areastyle_opts=opts.AreaStyleOpts(opacity=0.15),
            )

        radar.set_global_opts(
            title_opts=opts.TitleOpts(
                title="🏰 各国角色情感分布雷达图",
                subtitle="按角色所属国家聚合",
                pos_left="center",
            ),
            legend_opts=opts.LegendOpts(pos_top="bottom"),
            tooltip_opts=opts.TooltipOpts(trigger="item"),
        )
        return radar

    # ── 图表 3: 评论热度 vs 好感度散点图 ──────────────────────

    def plot_heatmap_scatter(self, stats: pd.DataFrame) -> Scatter:
        """评论热度与好感度散点图（含地区着色）"""
        # 为每个角色添加地区信息
        stats["region"] = stats["character"].map(CHARACTER_REGION).fillna("未知")

        # 地区颜色映射
        region_colors = {
            "蒙德": "#91CC75",
            "璃月": "#FAC858",
            "稻妻": "#EE6666",
            "须弥": "#73C0DE",
            "枫丹": "#5470C6",
        }

        scatter = (
            Scatter(init_opts=opts.InitOpts(theme=self.theme, width="1000px", height="600px"))
        )

        # 按地区分组添加数据
        for region, color in region_colors.items():
            region_data = stats[stats["region"] == region]
            if region_data.empty:
                continue
            data_pairs = [
                [int(row["comment_count"]), round(row["avg_score"], 2)]
                for _, row in region_data.iterrows()
            ]
            labels = region_data["character"].tolist()
            scatter.add_xaxis(labels)
            scatter.add_yaxis(
                series_name=region,
                y_axis=data_pairs,
                symbol_size=12,
                color=color,
                label_opts=opts.LabelOpts(
                    is_show=True,
                    position="right",
                    formatter=JsCode("""
                        function(params) {
                            return params.name;
                        }
                    """),
                    font_size=10,
                ),
            )

        scatter.set_global_opts(
            title_opts=opts.TitleOpts(
                title="🔥 评论热度 vs 好感度",
                subtitle="X轴: 评论数(热度) | Y轴: 平均好感分 | 颜色: 所属国家",
                pos_left="center",
            ),
            xaxis_opts=opts.AxisOpts(
                name="评论数量（热度）",
                type_="value",
                splitline_opts=opts.SplitLineOpts(is_show=True),
            ),
            yaxis_opts=opts.AxisOpts(
                name="平均好感分",
                type_="value",
                min_=0,
                max_=10,
                splitline_opts=opts.SplitLineOpts(is_show=True),
            ),
            legend_opts=opts.LegendOpts(pos_top="bottom"),
            tooltip_opts=opts.TooltipOpts(
                formatter="{a}<br/>{b}: ({c})",
            ),
        )
        return scatter

    # ── 生成完整 HTML 报告 ────────────────────────────────────

    def generate_report(
        self,
        df: pd.DataFrame | None = None,
        analyzed_df: pd.DataFrame | None = None,
        stats: pd.DataFrame | None = None,
    ) -> Path:
        """生成完整的可视化报告"""
        if stats is None:
            raise ValueError("需要提供评分数据 stats")

        page = Page(
            page_title="原神角色口碑评估报告",
            layout=Page.SimplePageLayout,
        )

        # 图 1: 好感度排行
        try:
            bar = self.plot_sentiment_bar(stats)
            page.add(bar)
        except Exception as e:
            print(f"  ⚠ 柱状图生成失败: {e}")

        # 图 2: 雷达图
        if analyzed_df is not None:
            try:
                radar = self.plot_sentiment_radar(analyzed_df, stats)
                page.add(radar)
            except Exception as e:
                print(f"  ⚠ 雷达图生成失败: {e}")

        # 图 3: 散点图
        try:
            scatter = self.plot_heatmap_scatter(stats)
            page.add(scatter)
        except Exception as e:
            print(f"  ⚠ 散点图生成失败: {e}")

        out_path = OUTPUT_DIR / "genshin_sentiment_report.html"
        page.render(str(out_path))
        print(f"\n✓ 可视化报告已生成 → {out_path}")
        return out_path


# ── 简易命令行入口 ────────────────────────────────────────────

if __name__ == "__main__":
    analyzed_files = list(CLEANED_DIR.glob("*analyzed.csv"))
    stats_files = list(CLEANED_DIR.glob("*ranking.csv"))

    df = pd.read_csv(analyzed_files[-1], encoding="utf-8-sig") if analyzed_files else None
    stats = pd.read_csv(stats_files[-1], encoding="utf-8-sig") if stats_files else None

    if stats is None:
        from scorer import PopularityScorer

        if df is None:
            print("未找到数据，请先运行完整流程")
        else:
            scorer = PopularityScorer()
            stats = scorer.calculate(df)

    viz = Visualizer()
    viz.generate_report(analyzed_df=df, stats=stats)
