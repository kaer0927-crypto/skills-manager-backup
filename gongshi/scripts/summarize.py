#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按天汇总工时记录，核对每日上限与月度总量。

用法:
    python3 summarize.py hours.json config.json [--write 台账.md]

hours.json 由 `make_js.py audit` 生成的脚本产出，结构 {系统任务名: [{date,hours,text}]}。
"""
import argparse
import json
from collections import defaultdict


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hours")
    ap.add_argument("config")
    ap.add_argument("--write", default=None)
    a = ap.parse_args()

    hours = json.load(open(a.hours, encoding="utf-8"))
    cfg = json.load(open(a.config, encoding="utf-8"))
    tasks = cfg.get("tasks") or {}
    limit = float(cfg.get("daily_limit", 10))
    target = cfg.get("total_target")

    name2topic = {v: k for k, v in tasks.items()}
    byday = defaultdict(lambda: defaultdict(float))

    print("| 日期 | " + " | ".join(name2topic.get(n, n) for n in hours) + " | 合计 | 判定 |")
    print("|---" * (len(hours) + 3) + "|")
    for name, recs in hours.items():
        for r in recs:
            byday[r["date"]][name2topic.get(name, name)] += r["hours"]

    topics = list(tasks.keys())
    over = []
    total = 0.0
    for d in sorted(byday):
        vals = {t: byday[d].get(t, 0) for t in topics}
        s = sum(vals.values())
        total += s
        if s > limit:
            over.append((d, s))
        print(f"| {d} | " + " | ".join(f"{vals[t]:g}" if vals[t] else "—" for t in topics) +
              f" | **{s:g}** | {'超 %.1f' % (s - limit) if s > limit else 'OK'} |")

    print()
    print("按主题：")
    for t in topics:
        recs = hours.get(tasks[t], [])
        print(f"  {t}\t{len(recs)} 条\t{round(sum(r['hours'] for r in recs), 1)}h")
    print(f"  合计\t{sum(len(v) for v in hours.values())} 条\t{round(total, 1)}h")
    print()
    print(f"单日上限 {limit:g}h：超标 {len(over)} 天" + (f" -> {over}" if over else "，全部合规"))
    if target:
        print(f"月度目标 {target:g}h：当前 {total:g}h，差额 {round(total - float(target), 1):+}h")

    if a.write:
        lines = [f"# 工时台账（上限 {limit:g}h/天）", "",
                 "| 日期 | " + " | ".join(topics) + " | 合计 |", "|---" * (len(topics) + 2) + "|"]
        for d in sorted(byday):
            vals = {t: byday[d].get(t, 0) for t in topics}
            lines.append(f"| {d} | " + " | ".join(f"{vals[t]:g}" if vals[t] else "—" for t in topics) +
                         f" | **{sum(vals.values()):g}** |")
        lines += ["", f"合计 **{round(total, 1)}h**，{sum(len(v) for v in hours.values())} 条。", ""]
        open(a.write, "w", encoding="utf-8").write("\n".join(lines))
        print(f"台账已写入 {a.write}")


if __name__ == "__main__":
    main()
