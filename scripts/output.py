import pandas as pd

# 读取 parquet
df = pd.read_parquet('data/dwd/diary_entries.parquet')

# 现在所有记录都是有效的（无效的已经在采集时被过滤掉了）
print(f"📊 总记录数: {len(df)}")
print(f"📅 日期范围: {df['date'].min()} ~ {df['date'].max()}")
print(f"📖 总天数: {df['date'].nunique()} 天")
print(f"\n列名: {df.columns.tolist()}")

# 导出为 CSV（Excel 可以打开，utf-8-sig 保证中文不乱码）
df.to_csv('data/dwd/diary_entries.csv', index=False, encoding='utf-8-sig')

print(f"\n✅ 已导出 {len(df)} 条记录到 data/dwd/diary_entries.csv")