#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脚本名称: 02_dws_aggregation.py
阶段: DWS层数据汇总
功能: 从DWD层读取明细数据 → 按天/时段/星期汇总 → 生成DWS层
输入: data/dwd/diary_entries.parquet
输出: data/dws/daily_emotion.parquet (按天汇总)
      data/dws/hourly_emotion.parquet (按时段汇总)
      data/dws/weekday_emotion.parquet (按星期汇总)
"""

import sys
import pandas as pd
from pathlib import Path
import yaml
from snownlp import SnowNLP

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
DWD_DIR = PROJECT_ROOT / config['paths']['dwd_dir']
DWS_DIR = PROJECT_ROOT / config['paths']['dws_dir']
DWS_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# 2. 情绪打分函数
# ============================================================
def get_emotion_score(text: str) -> float:
    """
    使用 SnowNLP 对正文进行情绪打分
    返回: 0~1 之间的浮点数，越接近1越积极
    """
    if not text or len(text.strip()) < 3:
        return 0.5
    try:
        s = SnowNLP(text)
        return s.sentiments
    except:
        return 0.5


# ============================================================
# 3. 主处理流程
# ============================================================
def main():
    print("=" * 70)
    print("📊 DWS层数据汇总脚本")
    print("=" * 70)

    # 读取DWD层数据
    input_path = DWD_DIR / 'diary_entries.parquet'
    if not input_path.exists():
        print(f"❌ DWD数据不存在: {input_path}")
        print("   请先运行 01_ingest_ods.py")
        sys.exit(1)

    print(f"\n📂 读取DWD数据: {input_path}")
    df = pd.read_parquet(input_path)
    print(f"   总记录数: {len(df)}")
    print(f"   日期范围: {df['date'].min()} ~ {df['date'].max()}")

    # ============================================================
    # 步骤1：对每条日记进行情绪打分（SnowNLP）
    # ============================================================
    print("\n⏳ 正在对正文进行情绪打分...")
    df['emotion_score_snownlp'] = df['content'].apply(get_emotion_score)

    # 同时保留原始的情绪标签（从日记中提取的）
    # 将 emotion 映射为数值（备用）
    emotion_value_map = {
        '😀 不错': 0.7, '😊友好': 0.7, '😀 不错': 0.7,
        '😐一般': 0.5, '😐 一般': 0.5, '😤 沮丧': 0.3,
        '😞': 0.3, '😟': 0.3, '😠': 0.2, '😡': 0.2,
        '😢': 0.3, '😭': 0.2
    }
    df['emotion_value'] = df['emotion'].map(emotion_value_map).fillna(0.5)

    print(f"   情绪打分完成!")

    # ============================================================
    # 步骤2：按天汇总（daily_emotion）
    # ============================================================
    print("\n⏳ 按天汇总...")
    daily = df.groupby('date').agg({
        'emotion_score_snownlp': ['mean', 'std', 'min', 'max'],
        'emotion_value': ['mean', 'min', 'max'],
        'content': 'count',  # 篇数
    }).reset_index()

    # 展平列名
    daily.columns = [
        'date',
        'avg_emotion', 'std_emotion', 'min_emotion', 'max_emotion',
        'avg_emotion_value', 'min_emotion_value', 'max_emotion_value',
        'entry_count'
    ]
    daily['date'] = pd.to_datetime(daily['date'])
    daily = daily.sort_values('date').reset_index(drop=True)

    # 保存
    daily_path = DWS_DIR / 'daily_emotion.parquet'
    daily.to_parquet(daily_path, index=False)
    print(f"   ✅ 按天汇总: {daily_path} ({len(daily)} 天)")

    # ============================================================
    # 步骤3：按时段汇总（hourly_emotion）
    # ============================================================
    print("\n⏳ 按时段汇总...")
    # 从 write_time 提取小时
    df['hour'] = pd.to_datetime(df['write_time'], format='%H:%M').dt.hour

    # 定义时段
    def get_time_slot(hour):
        if 5 <= hour < 9:
            return '早晨 (5-9点)'
        elif 9 <= hour < 12:
            return '上午 (9-12点)'
        elif 12 <= hour < 14:
            return '中午 (12-14点)'
        elif 14 <= hour < 18:
            return '下午 (14-18点)'
        elif 18 <= hour < 21:
            return '傍晚 (18-21点)'
        elif 21 <= hour < 24:
            return '夜晚 (21-24点)'
        else:
            return '深夜 (0-5点)'

    df['time_slot'] = df['hour'].apply(get_time_slot)

    hourly = df.groupby('time_slot').agg({
        'emotion_score_snownlp': ['mean', 'std', 'count'],
        'emotion_value': 'mean'
    }).reset_index()

    hourly.columns = ['time_slot', 'avg_emotion', 'std_emotion', 'entry_count', 'avg_emotion_value']
    hourly = hourly.sort_values('avg_emotion', ascending=False)

    hourly_path = DWS_DIR / 'hourly_emotion.parquet'
    hourly.to_parquet(hourly_path, index=False)
    print(f"   ✅ 按时段汇总: {hourly_path}")
    for _, row in hourly.iterrows():
        print(f"      {row['time_slot']}: 平均情绪 {row['avg_emotion']:.3f} ({row['entry_count']} 篇)")

    # ============================================================
    # 步骤4：按星期汇总（weekday_emotion）
    # ============================================================
    print("\n⏳ 按星期汇总...")
    # 从 date 提取星期几
    weekday_map = {
        0: 'Monday', 1: 'Tuesday', 2: 'Wednesday',
        3: 'Thursday', 4: 'Friday', 5: 'Saturday', 6: 'Sunday'
    }
    df['weekday'] = df['date'].dt.dayofweek.map(weekday_map)

    weekday_agg = df.groupby('weekday').agg({
        'emotion_score_snownlp': ['mean', 'std', 'count'],
        'emotion_value': 'mean'
    }).reset_index()

    weekday_agg.columns = ['weekday', 'avg_emotion', 'std_emotion', 'entry_count', 'avg_emotion_value']
    # 按星期顺序排序
    weekday_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    weekday_agg['order'] = weekday_agg['weekday'].apply(lambda x: weekday_order.index(x) if x in weekday_order else 999)
    weekday_agg = weekday_agg.sort_values('order').drop('order', axis=1).reset_index(drop=True)

    weekday_path = DWS_DIR / 'weekday_emotion.parquet'
    weekday_agg.to_parquet(weekday_path, index=False)
    print(f"   ✅ 按星期汇总: {weekday_path}")
    for _, row in weekday_agg.iterrows():
        print(f"      {row['weekday']}: 平均情绪 {row['avg_emotion']:.3f} ({row['entry_count']} 篇)")

    # ============================================================
    # 步骤5：打印摘要
    # ============================================================
    print("\n" + "=" * 70)
    print("✅ DWS层汇总完成!")
    print(f"   📊 按天汇总: {len(daily)} 天")
    print(f"   📊 按时段汇总: {len(hourly)} 个时段")
    print(f"   📊 按星期汇总: {len(weekday_agg)} 天")
    print(f"\n   📁 输出目录: {DWS_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()
