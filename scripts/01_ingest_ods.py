#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脚本名称: 01_ingest_ods.py
阶段: DWD层数据采集
功能: 从ODS层读取日记文件 → 按分隔线拆分为多篇 → 固定位置提取
输入: data/ods/**/* (递归扫描所有子目录)
输出: data/dwd/diary_entries.parquet
      data/metadata/ingestion_log.csv
"""

import re
import sys
import hashlib
from pathlib import Path
from datetime import datetime
import pandas as pd
import yaml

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
ODS_DIR = PROJECT_ROOT / config['paths']['ods_dir']
DWD_DIR = PROJECT_ROOT / config['paths']['dwd_dir']
METADATA_DIR = PROJECT_ROOT / config['paths']['metadata_dir']
DWD_DIR.mkdir(parents=True, exist_ok=True)
METADATA_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. 月份映射
# ============================================================
MONTH_MAP = {
    'January': 1, 'February': 2, 'March': 3, 'April': 4,
    'May': 5, 'June': 6, 'July': 7, 'August': 8,
    'September': 9, 'October': 10, 'November': 11, 'December': 12
}


def split_entries(content: str) -> list:
    """按分隔线拆分多篇日记，去除空行"""
    separator_pattern = r'[_\-=*]{10,}'
    parts = re.split(separator_pattern, content)
    entries = []
    for part in parts:
        part = part.strip()
        if part:
            lines = part.splitlines()
            start_idx = 0
            while start_idx < len(lines) and not lines[start_idx].strip():
                start_idx += 1
            if start_idx < len(lines):
                cleaned = '\n'.join(lines[start_idx:]).strip()
                if cleaned:
                    entries.append(cleaned)
    return entries


def parse_single_entry(entry_text: str, file_name: str) -> dict:
    """解析单篇日记 - 固定位置提取，支持提取 weekday"""
    if not entry_text or not entry_text.strip():
        return {'success': False, 'error': '日记内容为空'}

    lines = entry_text.splitlines()
    if not lines:
        return {'success': False, 'error': '无内容行'}

    # 找到第一个非空行
    first_line_idx = 0
    while first_line_idx < len(lines) and not lines[first_line_idx].strip():
        first_line_idx += 1

    if first_line_idx >= len(lines):
        return {'success': False, 'error': '没有有效内容行'}

    first_line = lines[first_line_idx].strip()

    # 如果第一行是"一日回顾"标题，跳过它
    if '一日回顾' in first_line:
        first_line_idx += 1
        while first_line_idx < len(lines) and not lines[first_line_idx].strip():
            first_line_idx += 1

        if first_line_idx >= len(lines):
            return {'success': False, 'error': '一日回顾标题后无有效日期行'}

        first_line = lines[first_line_idx].strip()

    # ============================================================
    # 解析日期行：提取 date, write_time, weekday
    # ============================================================
    date = None
    write_time = None
    weekday = None

    # ---------- 中文格式 ----------
    # 匹配: 2025年3月4日 11:19 或 2025年3月4日 11:19星期四
    chinese_pattern = r'(\d{4})年(\d{1,2})月(\d{1,2})日\s+(\d{1,2}):(\d{2})(.*)$'
    match = re.search(chinese_pattern, first_line)
    if match:
        year, month, day, hour, minute, suffix = match.groups()
        date = f"{year}-{int(month):02d}-{int(day):02d}"
        write_time = f"{int(hour):02d}:{minute}"
        # 提取星期（suffix 中可能包含 "星期四" 或 "Thursday"）
        if suffix:
            suffix = suffix.strip()
            weekday_match = re.search(r'(星期[一二三四五六日]|周[一二三四五六日])', suffix)
            if weekday_match:
                weekday = weekday_match.group(1)
            elif re.search(r'Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday', suffix, re.IGNORECASE):
                weekday = re.search(r'(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)', suffix, re.IGNORECASE).group(1)
    else:
        # 尝试只匹配日期（无时间）
        date_match = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', first_line)
        if date_match:
            year, month, day = date_match.groups()
            date = f"{year}-{int(month):02d}-{int(day):02d}"
            time_match = re.search(r'(\d{1,2}):(\d{2})', first_line)
            if time_match:
                hour, minute = time_match.groups()
                write_time = f"{int(hour):02d}:{minute}"
            else:
                write_time = "00:00"

    # ---------- 英文格式 ----------
    if not date:
        # 匹配: March 22, 2026 at 00:34Thursday 或 March 22, 2026 at 00:34
        english_pattern = r'([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})\s+at\s+(\d{1,2}):(\d{2})([A-Za-z]*)$'
        match = re.search(english_pattern, first_line)
        if match:
            month_str, day, year, hour, minute, suffix = match.groups()
            month = MONTH_MAP.get(month_str)
            if month:
                date = f"{year}-{month:02d}-{int(day):02d}"
                write_time = f"{int(hour):02d}:{minute}"
                if suffix:
                    suffix = suffix.strip()
                    if suffix in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']:
                        weekday = suffix

    # 如果还是没有日期，尝试从 "一日回顾" 格式提取
    if not date:
        review_chinese = r'一日回顾[：:]\s*(\d{4})年(\d{1,2})月(\d{1,2})日'
        match = re.search(review_chinese, first_line)
        if match:
            year, month, day = match.groups()
            date = f"{year}-{int(month):02d}-{int(day):02d}"
            write_time = "00:00"

    if not date:
        review_english = r'一日回顾[：:]\s*([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})'
        match = re.search(review_english, first_line)
        if match:
            month_str, day, year = match.groups()
            month = MONTH_MAP.get(month_str)
            if month:
                date = f"{year}-{month:02d}-{int(day):02d}"
                write_time = "00:00"

    if not date:
        return {'success': False, 'error': f'第一行无法解析日期: {first_line[:80]}...'}

    # ============================================================
    # 正文：从日期行之后开始遍历
    # ============================================================
    emotion = None
    content_parts = []
    is_first_item = True

    for line in lines[first_line_idx + 1:]:
        line = line.strip()
        if not line:
            continue

        if not line.startswith('-'):
            content_parts.append(line)
            continue

        if '：' in line:
            key, value = line.split('：', 1)
        elif ':' in line:
            key, value = line.split(':', 1)
        else:
            content_parts.append(line)
            continue

        key = key.strip().lstrip('-').strip()
        value = value.strip()

        if not value:
            continue

        # 第一条 - xxx： 行（包含情绪）
        if is_first_item:
            is_first_item = False
            emotion = value.split('|')[0].strip()
            if '|' in value:
                rest = value.split('|', 1)[1].strip()
                if rest:
                    content_parts.append(rest)
        else:
            content_parts.append(value)

    if not emotion:
        emotion = '😐 一般'

    content = '\n'.join(content_parts)

    if not content:
        return {'success': False, 'error': '正文为空'}

    return {
        'success': True,
        'date': date,
        'write_time': write_time,
        'weekday': weekday,
        'emotion': emotion,
        'content': content,
        'file_name': file_name
    }


def read_file_content(file_path: Path) -> str:
    encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1']
    for encoding in encodings:
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                return f.read().strip()
        except UnicodeDecodeError:
            continue
    return ''


def compute_file_md5(file_path: Path) -> str:
    hash_md5 = hashlib.md5()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


# ============================================================
# 3. 主处理流程
# ============================================================
def main():
    print("=" * 70)
    print("📝 DWD层数据采集脚本（含 weekday 提取）")
    print(f"   输入目录: {ODS_DIR}")
    print(f"   输出目录: {DWD_DIR}")
    print("=" * 70)

    if not ODS_DIR.exists():
        print(f"❌ ODS目录不存在: {ODS_DIR}")
        sys.exit(1)

    all_items = list(ODS_DIR.glob('**/*'))
    txt_files = [f for f in all_items if f.is_file()]
    txt_files = sorted(txt_files)

    print(f"\n📂 发现 {len(txt_files)} 个文件")
    if not txt_files:
        print("⚠️  未找到任何文件")
        sys.exit(0)

    records = []
    ingestion_log = []
    success_count = 0
    failed_count = 0

    print("\n⏳ 开始解析文件...\n")

    for idx, file_path in enumerate(txt_files, 1):
        rel_path = file_path.relative_to(ODS_DIR)
        content = read_file_content(file_path)
        file_md5 = compute_file_md5(file_path)

        entries = split_entries(content)

        if not entries:
            print(f"  [{idx:3d}] ⚠️  {rel_path} → 无有效日记内容")
            ingestion_log.append({
                'file_name': str(rel_path),
                'file_md5': file_md5,
                'processed_at': datetime.now().isoformat(),
                'record_status': 'SKIPPED',
                'error_message': '无有效日记内容'
            })
            failed_count += 1
            continue

        file_success = 0
        file_failed = 0

        for entry_idx, entry_text in enumerate(entries):
            parse_result = parse_single_entry(entry_text, str(rel_path))

            if not parse_result['success']:
                file_failed += 1
                print(f"  [{idx:3d}] ❌ {rel_path} (第{entry_idx+1}篇) → {parse_result['error']}")
                continue

            min_length = config['data_quality'].get('min_text_length', 5)
            if len(parse_result['content']) < min_length:
                file_failed += 1
                print(f"  [{idx:3d}] ⏭️  {rel_path} (第{entry_idx+1}篇) → {parse_result['date']} {parse_result['write_time']} (正文过短)")
                continue

            # ★★★ 关键修复：包含 weekday ★★★
            records.append({
                'date': parse_result['date'],
                'write_time': parse_result['write_time'],
                'weekday': parse_result['weekday'],
                'emotion': parse_result['emotion'],
                'content': parse_result['content'],
                'file_name': str(rel_path)
            })

            file_success += 1
            success_count += 1

        if file_success > 0:
            last = records[-1]
            preview = last['content'][:30] + '...' if len(last['content']) > 30 else last['content']
            weekday_display = last['weekday'] if last['weekday'] else 'NULL'
            print(f"  [{idx:3d}] ✅ {rel_path} → {file_success} 篇 (最新: {last['date']} {last['write_time']} {weekday_display} | {last['emotion']})")
        else:
            print(f"  [{idx:3d}] ❌ {rel_path} → 所有 {len(entries)} 篇解析失败")

        ingestion_log.append({
            'file_name': str(rel_path),
            'file_md5': file_md5,
            'processed_at': datetime.now().isoformat(),
            'record_status': 'SUCCESS' if file_success > 0 else 'FAILED',
            'error_message': f'成功: {file_success}, 失败: {file_failed}'
        })

    # 写入DWD层
    print("\n" + "-" * 70)
    print("💾 写入DWD层...")

    if not records:
        print("   ❌ 没有有效记录")
        sys.exit(1)

    df = pd.DataFrame(records)
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values(['date', 'write_time']).reset_index(drop=True)

    # ★★★ 关键修复：列顺序包含 weekday ★★★
    df = df[['date', 'write_time', 'weekday', 'emotion', 'content', 'file_name']]

    output_path = DWD_DIR / 'diary_entries.parquet'
    df.to_parquet(output_path, index=False, engine='pyarrow')

    print(f"   ✅ 输出: {output_path}")
    print(f"      总记录: {len(df)}")
    print(f"      Columns: {df.columns.tolist()}")

    log_df = pd.DataFrame(ingestion_log)
    log_path = METADATA_DIR / 'ingestion_log.csv'
    log_df.to_csv(log_path, index=False, encoding='utf-8')
    print(f"   📋 日志: {log_path}")

    print("\n" + "=" * 70)
    print("✅ 采集完成")
    if len(df) > 0:
        print(f"   📅 日期范围: {df['date'].min()} ~ {df['date'].max()}")
        print(f"   📖 总天数: {df['date'].nunique()} 天")
        print(f"   📝 总日记篇数: {len(df)}")
        print(f"\n   📊 星期分布:")
        weekday_counts = df['weekday'].value_counts()
        for wd, count in weekday_counts.head(10).items():
            print(f"      {wd}: {count} 条")
        print(f"\n   📊 情绪分布 (Top 10):")
        for emo, count in df['emotion'].value_counts().head(10).items():
            print(f"      {emo}: {count} 条")
    print("=" * 70)


if __name__ == "__main__":
    main()