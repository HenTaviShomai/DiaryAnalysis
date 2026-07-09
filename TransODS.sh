#!/bin/bash
# ============================================
# 日记文件 → ODS 层 拷贝+重命名脚本
# 源目录：/Users/kerbear/Downloads/OriginalDiary
# 目标目录：/Users/kerbear/IdeaProjects/DiaryAnalysis/data/ods
# 兼容 macOS 默认 Bash 3.x
# ============================================

set -e

SRC_DIR="/Users/kerbear/Downloads/OriginalDiary"
DST_DIR="/Users/kerbear/IdeaProjects/DiaryAnalysis/data/ods"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}日记 → ODS 拷贝工具${NC}"
echo -e "${BLUE}源: ${SRC_DIR}${NC}"
echo -e "${BLUE}目标: ${DST_DIR}${NC}"
echo -e "${BLUE}========================================${NC}"

# ---- 月份转数字函数（用 case 替代关联数组） ----
month_to_num() {
    case "$1" in
        January|Jan)   echo "01" ;;
        February|Feb)  echo "02" ;;
        March|Mar)     echo "03" ;;
        April|Apr)     echo "04" ;;
        May)           echo "05" ;;
        June|Jun)      echo "06" ;;
        July|Jul)      echo "07" ;;
        August|Aug)    echo "08" ;;
        September|Sep) echo "09" ;;
        October|Oct)   echo "10" ;;
        November|Nov)  echo "11" ;;
        December|Dec)  echo "12" ;;
        *)             echo "" ;;
    esac
}

mkdir -p "$DST_DIR"

count_copied=0
count_conflict=0
count_skipped=0

# 查找所有 .txt 文件
find "$SRC_DIR" -type f -name "*.txt" | while read -r filepath; do
    filename=$(basename "$filepath")
    dirpath=$(dirname "$filepath")

    parent_dir=$(basename "$dirpath")
    grandparent_dir=$(basename "$(dirname "$dirpath")")

    year=""
    month_num=""
    day=""
    is_special=false

    # ---- 情况1：特殊格式 "一日回顾：2025年4月10日.txt" ----
    if echo "$filename" | grep -qE '一日回顾：[0-9]{4}年[0-9]{1,2}月[0-9]{1,2}日\.txt'; then
        # 用 sed 提取年月日
        year=$(echo "$filename" | sed -E 's/.*一日回顾：([0-9]{4})年[0-9]{1,2}月[0-9]{1,2}日\.txt/\1/')
        month_num=$(echo "$filename" | sed -E 's/.*一日回顾：[0-9]{4}年([0-9]{1,2})月[0-9]{1,2}日\.txt/\1/')
        day=$(echo "$filename" | sed -E 's/.*一日回顾：[0-9]{4}年[0-9]{1,2}月([0-9]{1,2})日\.txt/\1/')
        month_num=$(printf "%02d" "$month_num")
        day=$(printf "%02d" "$day")
        is_special=true
        echo -e "${YELLOW}→ 特殊格式: ${filename}${NC}"
    fi

    # ---- 情况2：普通格式 "April 10.txt" ----
    if [ "$is_special" = false ]; then
        # 提取月份名和日期
        month_name=$(echo "$filename" | sed -E 's/^([A-Za-z]+)[[:space:]]+[0-9]{1,2}\.txt$/\1/')
        day=$(echo "$filename" | sed -E 's/^[A-Za-z]+[[:space:]]+([0-9]{1,2})\.txt$/\1/')

        # 检查是否成功提取
        if [ -n "$month_name" ] && [ -n "$day" ] && [ "$month_name" != "$filename" ]; then
            month_num=$(month_to_num "$month_name")
            day=$(printf "%02d" "$day")

            if [ -z "$month_num" ]; then
                echo -e "${RED}⚠️  无法识别月份: ${filename}，跳过${NC}"
                count_skipped=$((count_skipped + 1))
                continue
            fi

            # 推断年份
            if echo "$grandparent_dir" | grep -qE '^20[0-9][0-9]$'; then
                year="$grandparent_dir"
            elif echo "$parent_dir" | grep -qE '^20[0-9][0-9]$'; then
                year="$parent_dir"
            else
                echo -e "${RED}⚠️  无法推断年份: ${filename} (路径: ${dirpath})，跳过${NC}"
                count_skipped=$((count_skipped + 1))
                continue
            fi
        else
            # 既不是特殊格式，也不是标准格式
            echo -e "${RED}⚠️  无法解析: ${filename}，跳过${NC}"
            count_skipped=$((count_skipped + 1))
            continue
        fi
    fi

    # 安全检查：确保所有变量都有值
    if [ -z "$year" ] || [ -z "$month_num" ] || [ -z "$day" ]; then
        echo -e "${RED}⚠️  解析结果不完整: ${filename} (year=$year, month=$month_num, day=$day)，跳过${NC}"
        count_skipped=$((count_skipped + 1))
        continue
    fi

    # ---- 组装目标文件名 ----
    new_name_base="${year}-${month_num}-${day}"

    if [ -f "$DST_DIR/${new_name_base}.txt" ]; then
        idx=1
        while [ -f "$DST_DIR/${new_name_base}_$(printf "%03d" $idx).txt" ]; do
            idx=$((idx + 1))
        done
        new_name="${new_name_base}_$(printf "%03d" $idx).txt"
        echo -e "${YELLOW}  ⚠️  冲突，自动分配: ${new_name}${NC}"
        count_conflict=$((count_conflict + 1))
    else
        new_name="${new_name_base}.txt"
    fi

    # ---- 执行拷贝 ----
    cp "$filepath" "$DST_DIR/$new_name"
    echo -e "${GREEN}  ✅ ${filename} → ${new_name}${NC}"
    count_copied=$((count_copied + 1))
done

echo -e "${BLUE}========================================${NC}"
echo -e "${GREEN}✅ 拷贝完成！${NC}"
echo -e "   📄 成功拷贝: ${count_copied} 个文件"
echo -e "   ⚠️  冲突自动改名: ${count_conflict} 个"
echo -e "   ⏭️  跳过: ${count_skipped} 个"
echo -e "${BLUE}目标目录: ${DST_DIR}${NC}"