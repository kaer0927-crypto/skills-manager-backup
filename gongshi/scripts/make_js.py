#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 ego-browser 可执行的脚本（entry / edit / audit）。

用法:
    python3 make_js.py entry items.checked.json config.json <主题> --out entry.js
    python3 make_js.py edit  changes.json      config.json --out edit.js
    python3 make_js.py audit config.json --out audit.js [--hours-box hours.json]

生成后用 `ego-browser nodejs < entry.js` 执行。脚本内嵌参数，不读环境变量。
"""
import argparse
import json
import sys

PRELUDE = r"""
const CFG = __CFG__;
const { system_url, space_name } = CFG;

async function resolvePage() {
  const spaces = await listTaskSpaces();
  const entry = spaces.find(s => s.name === space_name);
  if (!entry) throw new Error("未找到 Space：「" + space_name + "」，请确认浏览器已打开该空间");
  const task =
    entry.ownership === "user" ? await claimTaskSpace(entry.id) :
    entry.ownership === "agentDelegatedToUser" ? await takeOverTaskSpace(entry.id) :
    await taskSpace(entry.id);
  let page = null;
  for (const p of await task.pages()) {
    const u = await p.url();
    if (u && u.startsWith(system_url)) { page = p; break; }
  }
  if (!page) {
    for (const t of await task.tabs()) {
      if ((t.url || "").startsWith(system_url)) { page = await task.adopt(t.page); break; }
    }
  }
  if (!page) throw new Error("未找到工时系统页面，请先在浏览器打开 " + system_url);
  return page;
}

async function openTask(page, name) {
  const url = await page.url();
  if (!url || !/\/task/.test(url)) {
    throw new Error("当前页面不是工时任务列表（" + url + "）。请先让页面停在形如 " +
      system_url + "/#/pm/project/<项目ID>/task1 的列表页再执行。");
  }
  try {
    await page.click('text="' + name + '"');
  } catch (e) {
    throw new Error("列表里找不到任务「" + name + "」，请核对 config.tasks 的精确任务名");
  }
  await page.waitForSelector('css=.info-form-item[title="已用工时"]', { state: "visible" });
  await page.waitForTimeout(700);
}

async function ensurePanel(page) {
  const has = await page.evaluate(() =>
    [...document.querySelectorAll("tr.table-row")].some(tr =>
      tr.querySelectorAll("td").length >= 4 &&
      /^\d{2}-\d{2}\s+[\d.]+h/.test(tr.querySelectorAll("td")[0].innerText.trim())));
  if (!has) {
    await page.click("text=查看");
    await page.waitForTimeout(1700);
  }
}

async function setDate(page, date) {
  const sel = 'css=.ivu-modal .ivu-date-picker input';
  for (let i = 0; i < 3; i++) {
    await page.click(sel);
    await page.waitForTimeout(450);
    await page.keyboard.press("ControlOrMeta+a");
    await page.waitForTimeout(150);
    await page.keyboard.type(date, { delay: 55 });
    await page.waitForTimeout(680);
    await page.keyboard.press("Enter");
    await page.waitForTimeout(450);
    const v = await page.evaluate(() => document.querySelector(".ivu-modal .ivu-date-picker input").value);
    if (v === date) return v;
  }
  return null;
}
"""

ENTRY = r"""
const items = CFG.items;
const page = await resolvePage();
await openTask(page, CFG.task_name);

let ok = 0;
for (let i = 0; i < items.length; i++) {
  const it = items[i];
  const rec = { n: i + 1, date: it.date, ok: false };
  try {
    await page.click('css=.info-form-item[title="已用工时"] .ivu-icon-md-add');
    await page.waitForSelector('css=.ivu-modal textarea', { state: "visible" });
    await page.fill('css=.ivu-modal textarea', it.item);
    await page.waitForTimeout(250);
    const dv = await setDate(page, it.date);
    if (dv !== it.date) throw new Error("日期未生效：" + dv);
    rec.hours = await page.evaluate(() => document.querySelector(".ivu-modal .ivu-input-number-input").value);
    await page.click("css=.ivu-modal-footer button");
    await page.waitForTimeout(1600);
    rec.closed = await page.evaluate(() => !document.querySelector(".ivu-modal-wrap"));
    rec.ok = rec.closed === true;
  } catch (e) {
    rec.error = String(e).slice(0, 160);
  }
  if (rec.ok) ok++;
  console.log(JSON.stringify(rec));
  if (!rec.ok) { console.log("STOP: 本条失败，后续未执行"); break; }
  await page.waitForTimeout(400);
}

const used = await page.evaluate(() => {
  const el = document.querySelector('.info-form-item[title="已用工时"]');
  return el ? el.innerText.replace(/\s+/g, " ").trim() : "n/a";
});
console.log("已用工时/记录面板：" + used);
console.log("RESULT: " + ok + "/" + items.length + " 条写入成功");
"""

EDIT = r"""
const changes = CFG.changes;
const page = await resolvePage();
let cur = null, ok = 0;

for (const c of changes) {
  if (cur !== c.topic) { await openTask(page, CFG.tasks[c.topic]); await ensurePanel(page); cur = c.topic; }
  const rec = { topic: c.topic, date: c.date, from: c.from, to: c.to, ok: false };
  try {
    const found = await page.evaluate((p) => {
      const rows = [...document.querySelectorAll("tr.table-row")].filter(tr => tr.querySelectorAll("td").length >= 4);
      const r = rows.find(tr => {
        const d = tr.querySelectorAll("td")[0].innerText.trim().replace(/\s+/g, " ");
        const h = parseFloat(d.split(" ").slice(-1)[0]);
        return d.startsWith(p.date) && h === parseFloat(p.from);
      });
      if (!r) return false;
      const s = [...r.querySelectorAll("span")].find(x => x.textContent.trim() === "编辑");
      if (!s) return false;
      s.click();
      return true;
    }, c);
    if (!found) throw new Error("未找到 " + c.date + " " + c.from + "h 的记录");
    await page.waitForSelector('css=.ivu-modal .ivu-input-number-input', { state: "visible" });
    await page.waitForTimeout(400);
    await page.click("css=.ivu-modal .ivu-input-number-input");
    await page.waitForTimeout(250);
    await page.keyboard.press("ControlOrMeta+a");
    await page.waitForTimeout(150);
    await page.keyboard.type(String(c.to), { delay: 80 });
    await page.waitForTimeout(450);
    const cur2 = await page.evaluate(() => document.querySelector(".ivu-modal .ivu-input-number-input").value);
    if (parseFloat(cur2) !== parseFloat(c.to)) throw new Error("输入未生效：" + cur2);
    await page.click("css=.ivu-modal-footer button");
    await page.waitForTimeout(1700);
    rec.closed = await page.evaluate(() => !document.querySelector(".ivu-modal-wrap"));
    rec.shown = await page.evaluate((d) => {
      const rows = [...document.querySelectorAll("tr.table-row")].filter(tr => tr.querySelectorAll("td").length >= 4);
      return rows.filter(tr => tr.querySelectorAll("td")[0].innerText.trim().startsWith(d))
                 .map(tr => tr.querySelectorAll("td")[0].innerText.trim().replace(/\s+/g, " "));
    }, c.date);
    rec.ok = rec.closed === true;
  } catch (e) {
    rec.error = String(e).slice(0, 160);
  }
  if (rec.ok) ok++;
  console.log(JSON.stringify(rec));
  if (!rec.ok) { console.log("STOP: 本条失败，后续未执行"); break; }
  await page.waitForTimeout(350);
}
console.log("RESULT: " + ok + "/" + changes.length + " 条调整成功");
"""

AUDIT = r"""
const fs = await import("node:fs/promises");
const page = await resolvePage();
const out = {};

for (const topic of Object.keys(CFG.tasks)) {
  const name = CFG.tasks[topic];
  await openTask(page, name);
  await ensurePanel(page);
  const recs = await page.evaluate(() => {
    const rows = [...document.querySelectorAll("tr.table-row")].filter(tr => tr.querySelectorAll("td").length >= 4);
    return rows.map(tr => {
      const tds = tr.querySelectorAll("td");
      const head = tds[0].innerText.trim().replace(/\s+/g, " ");
      const m = head.match(/^(\d{2}-\d{2})\s+([\d.]+)h/);
      return m ? { date: m[1], hours: parseFloat(m[2]), text: (tds[1].innerText || "").trim() } : null;
    }).filter(Boolean);
  });
  out[name] = recs;
  console.log(name, "records:", recs.length, JSON.stringify(recs.map(r => r.date + ":" + r.hours)));
}

await fs.writeFile(CFG.hours_out, JSON.stringify(out, null, 1));
console.log("saved ->", CFG.hours_out);
"""

TEMPLATES = {"entry": ENTRY, "edit": EDIT, "audit": AUDIT}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["entry", "edit", "audit"])
    ap.add_argument("payload")
    ap.add_argument("config", nargs="?")
    ap.add_argument("topic", nargs="?")
    ap.add_argument("--out", required=True)
    ap.add_argument("--hours-box", default="hours.json")
    a = ap.parse_args()

    if a.mode == "audit":
        if a.config:
            sys.exit("audit 只需一个参数：make_js.py audit config.json --out audit.js")
        cfg = json.load(open(a.payload, encoding="utf-8"))
        data = None
    else:
        if not a.config:
            sys.exit(f"{a.mode} 模式需要 payload 与 config 两个参数")
        cfg = json.load(open(a.config, encoding="utf-8"))
        data = json.load(open(a.payload, encoding="utf-8"))

    call = {"system_url": cfg["system_url"], "space_name": cfg["space_name"], "tasks": cfg.get("tasks", {})}

    if a.mode == "entry":
        if not a.topic:
            sys.exit("entry 模式需要指定主题")
        if a.topic not in call["tasks"]:
            sys.exit(f"主题 {a.topic} 不在 config.tasks 中")
        call["task_name"] = call["tasks"][a.topic]
        call["items"] = [{"date": x["date"], "item": x["item"]} for x in data if x["topic"] == a.topic]
        if not call["items"]:
            sys.exit(f"主题 {a.topic} 没有待录条目")
    elif a.mode == "edit":
        call["changes"] = data
    else:
        call["hours_out"] = a.hours_box

    js = PRELUDE + TEMPLATES[a.mode]
    js = js.replace("__CFG__", json.dumps(call, ensure_ascii=False))
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(js)
    n = len(call.get("items") or call.get("changes") or [])
    print(f"生成 {a.out}（{a.mode}，{n} 条）")


if __name__ == "__main__":
    main()
