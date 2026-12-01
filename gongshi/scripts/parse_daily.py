#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析工作日报（xlsx / csv），输出 raw.json。

用法:
    python3 parse_daily.py <file.xlsx|csv> [--out raw.json]
                           [--sheet SHEET] [--time-col 填报时间] [--content-col 今日完成工作]

输出结构:
    [{"row": 2, "date": "2026-11-16", "time": "2026年11月16日 19:06", "text": "今日完成工作全文"}]
"""
import argparse
import csv
import json
import re
import sys


def norm_date(v):
    """把多种日期写法归一为 YYYY-MM-DD。"""
    if v is None:
        return None
    if hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    m = re.match(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", s)
    if m:
        y, mo, d = m.groups()
        return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
    return None


def find_header(rows, time_col, content_col, max_scan=15):
    """在前 max_scan 行内找到同时包含两列名的表头行。"""
    for i, row in enumerate(rows[:max_scan]):
        cells = [str(c or "").strip() for c in row]
        ti = next((j for j, c in enumerate(cells) if time_col in c), None)
        ci = next((j for j, c in enumerate(cells) if content_col in c), None)
        if ti is not None and ci is not None:
            return i, ti, ci, cells
    return None


def read_xlsx(path, sheet, time_col, content_col):
    try:
        import openpyxl
    except ImportError:
        sys.exit("需要 openpyxl：pip install openpyxl")
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    rows = [[ws.cell(r, c).value for c in range(1, ws.max_column + 1)]
            for r in range(1, ws.max_row + 1)]
    return rows


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [r for r in csv.reader(f)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--out", default="raw.json")
    ap.add_argument("--sheet", default=None)
    ap.add_argument("--time-col", default="填报时间")
    ap.add_argument("--content-col", default="今日完成工作")
    a = ap.parse_args()

    rows = read_csv(a.file) if a.file.lower().endswith(".csv") else read_xlsx(a.file, a.sheet, a.time_col, a.content_col)
    hit = find_header(rows, a.time_col, a.content_col)
    if not hit:
        sys.exit(f"未找到表头：需同时包含「{a.time_col}」与「{a.content_col}」")
    hi, ti, ci, cells = hit
    print(f"表头在第 {hi + 1} 行；{a.time_col} -> 第 {ti + 1} 列；{a.content_col} -> 第 {ci + 1} 列")

    out = []
    for i in range(hi + 1, len(rows)):
        row = rows[i]
        if ci >= len(row) or not row[ci]:
            continue
        raw_time = row[ti] if ti < len(row) else None
        out.append({
            "row": i + 1,
            "date": norm_date(raw_time),
            "time": str(raw_time) if raw_time is not None else "",
            "text": str(row[ci]).strip(),
        })

    bad = [r for r in out if not r["date"]]
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print(f"解析 {len(out)} 行 -> {a.out}")
    if bad:
        print(f"警告：{len(bad)} 行日期无法解析，行号 {[b['row'] for b in bad]}")
    if out:
        print(f"日期范围：{min(r['date'] for r in out if r['date'])} ~ {max(r['date'] for r in out if r['date'])}")


if __name__ == "__main__":
    main()
