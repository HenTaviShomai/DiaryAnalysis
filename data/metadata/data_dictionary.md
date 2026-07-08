# 日记分析项目 - 数据字典

## ODS层（原始数据）
| 字段名 | 类型 | 来源 | 说明 |
|--------|------|------|------|
| 文件名 | String | 文件系统 | 格式：YYYY-MM-DD_HHMM.txt，代表写入时间 |
| 文件内容 | Text | 日记正文 | 原始文本，未经任何清洗 |

## DWD层（明细数据）
| 字段名 | 类型 | 计算逻辑 | 说明 |
|--------|------|----------|------|
| dt | Date | 从文件名解析 | 日记日期 |
| entry_time | Time | 从文件名解析 | 写入时间（精确到分钟） |
| time_slot | String | entry_time衍生 | 凌晨/上午/下午/夜晚 |
| text | String | 从文件读取 | 清洗后的正文 |
| text_length | Int | len(text) | 正文字数 |
| emotion_score | Float | SnowNLP计算 | 情绪分，范围 -1 ~ 1 |
| emotion_label | String | emotion_score衍生 | 积极/中性/消极 |

## DWS层（按天汇总）
| 字段名 | 类型 | 计算逻辑 | 说明 |
|--------|------|----------|------|
| dt | Date | 分组键 | 日期 |
| avg_emotion | Float | avg(emotion_score) | 当日平均情绪 |
| total_words | Int | sum(text_length) | 当日总写作字数 |
| entry_count | Int | count(*) | 当日写作次数 |
| max_emotion | Float | max(emotion_score) | 当日最高情绪分（最积极的一条）|
| min_emotion | Float | min(emotion_score) | 当日最低情绪分（最消极的一条）|
