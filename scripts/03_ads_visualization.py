#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脚本名称: 03_ads_visualization.py
阶段: ADS层（应用层）- 可视化
功能: 从DWS层读取汇总数据，生成图表
输入: data/dws/*.parquet
输出: output/charts/*.png
"""

import sys
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
from pathlib import Path
import yaml

# 设置中文字体（Mac）
matplotlib.rcParams['font.sans-serif'] = ['PingFang SC', 'Heiti TC', 'Microsoft YaHei']
matplotlib.rcParams['axes.unicode_minus'] = False

# ============================================================
# 1. 加载配置
# ============================================================
def load_config():
    config_path = Path(__file__).parent.parent / "config.yaml"
    if not config_path.exists():
        print(f"❌ 配置文件不存在: {config_path}")
        sys.exit(1)
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

config = load_config()
PROJECT_ROOT = Path(__file__).parent.parent
DWS_DIR = PROJECT_ROOT / config['paths']['dws_dir']
CHARTS_DIR = PROJECT_ROOT / config['paths']['charts_dir']
CHARTS_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# 2. 图表1：情绪趋势折线图
# ============================================================
def plot_emotion_trend(daily_df):
    """情绪趋势折线图（过去半年）"""
    print("📈 生成情绪趋势图...")

    # 筛选过去半年
    latest = daily_df['date'].max()
    six_months_ago = latest - pd.DateOffset(days=180)
    df = daily_df[daily_df['date'] >= six_months_ago].copy()

    fig, ax = plt.subplots(figsize=(14, 6))

    # 主折线图
    ax.plot(df['date'], df['avg_emotion'],
            marker='o', linewidth=2, markersize=3, color='#1f77b4', label='每日情绪分')

    # 7日移动平均趋势线
    df['trend'] = df['avg_emotion'].rolling(window=7).mean()
    ax.plot(df['date'], df['trend'],
            linewidth=3, color='red', linestyle='--', label='7日移动平均趋势')

    # 参考线（0.5 = 中性分界线）
    ax.axhline(y=0.5, color='gray', linestyle=':', alpha=0.7, label='中性分界线 (0.5)')

    # 填充积极/消极区域
    ax.fill_between(df['date'], 0.5, df['avg_emotion'],
                    where=(df['avg_emotion'] >= 0.5), color='green', alpha=0.15)
    ax.fill_between(df['date'], df['avg_emotion'], 0.5,
                    where=(df['avg_emotion'] < 0.5), color='red', alpha=0.15)

    ax.set_title('📊 过去半年情绪变化趋势', fontsize=16, fontweight='bold')
    ax.set_xlabel('日期', fontsize=12)
    ax.set_ylabel('情绪分 (0~1, 越高越积极)', fontsize=12)
    ax.set_ylim(0.2, 0.8)
    ax.legend(loc='upper left')
    ax.grid(True, alpha=0.3)

    # 添加统计信息
    avg = df['avg_emotion'].mean()
    max_date = df.loc[df['avg_emotion'].idxmax(), 'date']
    min_date = df.loc[df['avg_emotion'].idxmin(), 'date']
    ax.text(0.02, 0.02, f"平均: {avg:.3f}  |  最高: {df['avg_emotion'].max():.3f} ({max_date.strftime('%Y-%m-%d')})  |  最低: {df['avg_emotion'].min():.3f} ({min_date.strftime('%Y-%m-%d')})",
            transform=ax.transAxes, fontsize=10, verticalalignment='bottom',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    plt.tight_layout()
    output_path = CHARTS_DIR / 'emotion_trend.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"   ✅ 已保存: {output_path}")


# ============================================================
# 3. 图表2：时段情绪对比柱状图
# ============================================================
def plot_hourly_emotion(hourly_df):
    """时段情绪对比柱状图"""
    print("📊 生成时段情绪对比图...")

    fig, ax = plt.subplots(figsize=(10, 6))

    # 按平均情绪排序
    df = hourly_df.sort_values('avg_emotion', ascending=True)

    colors = ['#2ca02c' if v >= 0.5 else '#d62728' for v in df['avg_emotion']]
    bars = ax.barh(df['time_slot'], df['avg_emotion'], color=colors, alpha=0.8)

    # 添加数值标签
    for bar, val in zip(bars, df['avg_emotion']):
        ax.text(val + 0.01, bar.get_y() + bar.get_height()/2,
                f'{val:.3f}', va='center', fontsize=10)

    ax.axvline(x=0.5, color='gray', linestyle='--', alpha=0.7, label='中性分界线')
    ax.set_xlim(0.2, 0.8)
    ax.set_title('📊 各时段平均情绪对比', fontsize=16, fontweight='bold')
    ax.set_xlabel('平均情绪分 (0~1)', fontsize=12)
    ax.set_ylabel('时段', fontsize=12)
    ax.legend()
    ax.grid(True, alpha=0.3, axis='x')

    plt.tight_layout()
    output_path = CHARTS_DIR / 'hourly_emotion.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"   ✅ 已保存: {output_path}")


# ============================================================
# 4. 图表3：星期情绪对比柱状图
# ============================================================
def plot_weekday_emotion(weekday_df):
    """星期情绪对比柱状图"""
    print("📊 生成星期情绪对比图...")

    fig, ax = plt.subplots(figsize=(10, 6))

    # 按星期顺序
    weekday_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    df = weekday_df.set_index('weekday').reindex(weekday_order).reset_index()

    colors = ['#1f77b4' if i < 5 else '#ff7f0e' for i in range(7)]  # 工作日蓝色，周末橙色

    bars = ax.bar(df['weekday'], df['avg_emotion'], color=colors, alpha=0.8)

    # 添加数值标签
    for bar, val in zip(bars, df['avg_emotion']):
        ax.text(bar.get_x() + bar.get_width()/2, val + 0.01,
                f'{val:.3f}', ha='center', fontsize=10)

    ax.axhline(y=0.5, color='gray', linestyle='--', alpha=0.7, label='中性分界线')
    ax.set_ylim(0.2, 0.8)
    ax.set_title('📊 各星期平均情绪对比', fontsize=16, fontweight='bold')
    ax.set_xlabel('星期', fontsize=12)
    ax.set_ylabel('平均情绪分 (0~1)', fontsize=12)
    ax.legend()
    ax.grid(True, alpha=0.3, axis='y')

    plt.tight_layout()
    output_path = CHARTS_DIR / 'weekday_emotion.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"   ✅ 已保存: {output_path}")


# ============================================================
# 5. 图表4：情绪分布饼图
# ============================================================
def plot_emotion_distribution(dwd_df=None):
    """情绪分布饼图 - 直接从DWD层读取"""
    print("📊 生成情绪分布饼图...")

    # 从DWD层读取（需要传入）
    if dwd_df is None:
        DWD_DIR = PROJECT_ROOT / config['paths']['dwd_dir']
        dwd_path = DWD_DIR / 'diary_entries.parquet'
        if dwd_path.exists():
            dwd_df = pd.read_parquet(dwd_path)
        else:
            print("   ⚠️  DWD数据不存在，跳过饼图")
            return

    # 将情绪分为三类
    def classify_emotion(emotion_str):
        positive = ['😀', '😊', '😃', '😄', '😁', '😍', '🙂', '不错', '友好', '好', '开心']
        negative = ['😤', '😞', '😟', '😠', '😡', '😢', '😭', '😩', '😫', '沮丧', '难过', '生气']
        for p in positive:
            if p in emotion_str:
                return '积极'
        for n in negative:
            if n in emotion_str:
                return '消极'
        return '中性'

    dwd_df['emotion_category'] = dwd_df['emotion'].apply(classify_emotion)
    counts = dwd_df['emotion_category'].value_counts()

    fig, ax = plt.subplots(figsize=(8, 8))
    colors = ['#2ca02c', '#ff7f0e', '#d62728']  # 积极绿、中性橙、消极红
    wedges, texts, autotexts = ax.pie(
        counts.values,
        labels=counts.index,
        autopct='%1.1f%%',
        colors=colors,
        startangle=90,
        explode=(0.05, 0.05, 0.05),
        textprops={'fontsize': 14}
    )
    ax.set_title('📊 日记情绪分布', fontsize=16, fontweight='bold')

    plt.tight_layout()
    output_path = CHARTS_DIR / 'emotion_distribution.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"   ✅ 已保存: {output_path}")


# ============================================================
# 6. 主流程
# ============================================================
def main():
    print("=" * 70)
    print("📊 ADS层可视化生成脚本")
    print(f"   输出目录: {CHARTS_DIR}")
    print("=" * 70)

    # 读取DWS层数据
    daily_path = DWS_DIR / 'daily_emotion.parquet'
    hourly_path = DWS_DIR / 'hourly_emotion.parquet'
    weekday_path = DWS_DIR / 'weekday_emotion.parquet'

    if not daily_path.exists():
        print(f"❌ DWS数据不存在: {daily_path}")
        print("   请先运行 02_dws_aggregation.py")
        sys.exit(1)

    print("\n📂 读取DWS层数据...")
    daily_df = pd.read_parquet(daily_path)
    hourly_df = pd.read_parquet(hourly_path)
    weekday_df = pd.read_parquet(weekday_path)
    print(f"   按天汇总: {len(daily_df)} 天")
    print(f"   按时段汇总: {len(hourly_df)} 个时段")
    print(f"   按星期汇总: {len(weekday_df)} 天")

    print("\n" + "-" * 70)
    print("📈 开始生成图表...\n")

    # 生成图表
    plot_emotion_trend(daily_df)
    plot_hourly_emotion(hourly_df)
    plot_weekday_emotion(weekday_df)

    # 读取DWD层数据生成饼图
    DWD_DIR = PROJECT_ROOT / config['paths']['dwd_dir']
    dwd_path = DWD_DIR / 'diary_entries.parquet'
    if dwd_path.exists():
        dwd_df = pd.read_parquet(dwd_path)
        plot_emotion_distribution(dwd_df)
    else:
        print("   ⚠️  DWD数据不存在，跳过饼图")

    print("\n" + "=" * 70)
    print("✅ ADS层可视化完成!")
    print(f"\n   📁 输出目录: {CHARTS_DIR}")
    print("   📄 生成的图表文件:")
    for p in CHARTS_DIR.glob('*.png'):
        print(f"      - {p.name}")
    print("=" * 70)


if __name__ == "__main__":
    main()