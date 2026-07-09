import pandas as pd

# 读取 parquet 文件
df = pd.read_parquet('data/dwd/diary_entries.parquet')

# 查看基本信息
print(f"总记录数: {len(df)}")
print(f"列名: {df.columns.tolist()}")
print("\n前5条数据:")
print(df.head())

# 查看数据概况
print("\n数据类型:")
print(df.dtypes)

# 查看统计信息
print("\n统计信息:")
print(df.describe())

# 只看有效记录

