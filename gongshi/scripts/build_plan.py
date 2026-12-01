#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 items.json 并生成人工复核清单 plan.md。

用法:
    python3 build_plan.py items.json config.json [--out-dir .]

config.json 见 references/config-schema.md。
校验项：主题存在、工作事项 ≤ max_chars、同主题同日不重复、未匹配项清单。
任一硬约束不通过即退出码 2，不生成 checked 文件。
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("items")
    ap.add_argument("config")
    ap.add_argument("--out-dir", default=".")
    a = ap.parse_args()

    items = load(a.items)
    cfg = load(a.config)
    tasks = cfg.get("tasks") or {}
    max_chars = int(cfg.get("max_chars", 200))
    fallback = cfg.get("fallback_topic") or ""

    errors, warns = [], []
    seen = defaultdict(list)
    matched, unmatched = [], []

    for it in items:
        topic = it.get("topic")
        date = it.get("date")
        text = (it.get("item") or "").strip()

        if not date or not text:
            errors.append(f"缺少日期或内容：{it}")
            continue
        if topic == "__UNMATCHED__":
            unmatched.append(it)
            topic = fallback
            it["topic"] = fallback
        if topic not in tasks:
            errors.append(f"主题未定义：{topic}（config.tasks 里没有）")
            continue
        if len(text) > max_chars:
            errors.append(f"{date} {topic} 工作事项 {len(text)} 字，超出 {max_chars}")
        seen[(topic, date)].append(len(text))
        matched.append(it)

    for (topic, date), lens in seen.items():
        if len(lens) > 1:
            errors.append(f"{date} {topic} 出现 {len(lens)} 条，同主题同日只应一条")

    if errors:
        print("硬约束未通过：")
        for e in errors:
            print("  ✗", e)
        sys.exit(2)

    items.sort(key=lambda x: (x["date"], x["topic"]))
    outd = a.out_dir
    os.makedirs(outd, exist_ok=True)
    with open(os.path.join(outd, "items.checked.json"), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)

    by_topic = Counter(x["topic"] for x in items)
    by_day = Counter(x["date"] for x in items)
    longest = max(items, key=lambda x: len(x["item"]))

    lines = ["# 工时录入清单", "",
             f"共 {len(items)} 条，覆盖 {len(by_day)} 个工作日；最长 {len(longest['item'])} 字（上限 {max_chars}）。", ""]
    if unmatched:
        lines += [f"## 未匹配到主题（已归入兜底「{fallback}」），请逐条确认", ""]
        for it in unmatched:
            lines.append(f"- {it['date']}｜{it['item'][:60]}")
        lines.append("")
    lines += ["## 按主题统计", "", "| 主题 | 系统任务名 | 条数 |", "|---|---|---|"]
    for t, c in by_topic.most_common():
        lines.append(f"| {t} | {tasks[t]} | {c} |")
    lines += ["", "## 明细", "", "| # | 日期 | 主题 | 字数 | 工作事项 |", "|---|---|---|---|---|"]
    for i, it in enumerate(items, 1):
        lines.append(f"| {i} | {it['date'][5:]} | {it['topic']} | {len(it['item'])} | {it['item'].replace('|', '/')} |")
    lines += ["", "## 每日条数", "", "| 日期 | 条数 |", "|---|---|"]
    for d in sorted(by_day):
        lines.append(f"| {d} | {by_day[d]} |")

    with open(os.path.join(outd, "plan.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"通过校验：{len(items)} 条 -> items.checked.json / plan.md")
    print("按主题：", dict(by_topic))
    if unmatched:
        print(f"未匹配 {len(unmatched)} 条，已归入「{fallback}」，需用户确认")


if __name__ == "__main__":
    main()
