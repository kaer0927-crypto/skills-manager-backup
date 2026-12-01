# 页面结构与选择器

以「项目任务列表 → 任务详情抽屉 → 工时记录」这条链路为准。以下选择器已在真实系统上验证。

## 定位页面

```js
const spaces = await listTaskSpaces();
const entry = spaces.find(s => s.name === space_name);
const task = entry.ownership === "user" ? await claimTaskSpace(entry.id) : await taskSpace(entry.id);
// 复用已打开的系统标签页
for (const p of await task.pages()) {
  const u = await p.url();
  if (u && u.startsWith(system_url)) { page = p; break; }
}
```

不要用 `taskSpace()` 新建空间，会丢掉用户已登录的会话。

## 任务列表

- 表格行为 `tr`，首格是 `#22852` 形式的 ID，第二格是任务名。
- 点击任务名文本即展开右侧抽屉：`page.click('text="任务名"')`，用引号做精确匹配，避免命中分类列里同名的文本。
- 抽屉内「已用工时」字段：`.info-form-item[title="已用工时"]`。

## 打开录入弹窗

```js
await page.click('css=.info-form-item[title="已用工时"] .ivu-icon-md-add');
await page.waitForSelector('css=.ivu-modal textarea', { state: "visible" });
```

## 弹窗字段

| 字段 | 选择器 | 说明 |
|---|---|---|
| 工作事项 | `.ivu-modal textarea` | 无 maxlength 属性，200 字是后端口径，前端不拦 |
| 开始时间 | `.ivu-modal .ivu-date-picker input` | 纯日期 `yyyy-MM-dd`，时分写不进去 |
| 耗费时间 | `.ivu-modal .ivu-input-number-input` | 必填，选完日期后系统自动预填 8 |
| 确定 | `.ivu-modal-footer button` | 全弹窗只有一个按钮 |
| 关闭 | `.ivu-modal-close` | 只关弹窗；**不要用 Esc** |

## 工时记录列表

点击「已用工时」右侧的「查看」切换出工时记录面板（再点一次收起）。

每个记录是一行 `tr.table-row`，四列：`MM-DD Nh` / 事项文本 / 记录人+时间 / `编辑`。

```js
// 按「日期 + 当前工时」精确定位，避免同一天多条时改错
const r = rows.find(tr => {
  const d = tr.querySelectorAll("td")[0].innerText.trim().replace(/\s+/g, " ");
  return d.startsWith(date) && parseFloat(d.split(" ").slice(-1)[0]) === from;
});
[...r.querySelectorAll("span")].find(x => x.textContent.trim() === "编辑").click();
```

「编辑」复用同一个「录入工时」弹窗，只改耗费时间时不要碰其他字段。

## 汇总读数

列表底部有 `实际工时总计：xxxh`；每行有「已用工时」列，可用于与本地汇总交叉核对。
