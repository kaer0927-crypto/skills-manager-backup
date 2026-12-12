# 数据结构

所有脚本通过 JSON 传递参数，不使用环境变量。工作目录建议为 `.gongshi/`。

## config.json

```json
{
  "system_url": "http://10.15.1.74:8888",
  "space_name": "Space：工时",
  "tasks": {
    "陕西消防标书": "陕西消防标书",
    "机关后勤": "机关后勤",
    "兰州公物仓": "兰州公物仓一期",
    "海南公车": "海南公车"
  },
  "fallback_topic": "机关后勤",
  "daily_limit": 10,
  "total_target": 178,
  "max_chars": 200,
  "scope": {
    "created_on": "2026-12-01",
    "note": "只处理创建时间在该日期的任务行"
  }
}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| system_url | 是 | 当次向用户确认，内网 IP 会变 |
| space_name | 是 | 浏览器里 TaskSpace 的名称，逐字一致 |
| tasks | 是 | 主题 → 系统任务名。**值是系统里的精确任务名**，模糊匹配在规划阶段完成 |
| fallback_topic | 是 | 用户指定的兜底主题，对应不上的一律归入 |
| daily_limit | 是 | 单日工时上限，默认 10 |
| total_target | 否 | 月度总工时目标；为空则跳过阶段 6 |
| max_chars | 否 | 工作事项字数上限，默认 200 |
| scope | 否 | 仅用于向用户复述范围，脚本不据此过滤 |

## raw.json（parse_daily.py 产出）

```json
[{"row": 2, "date": "2026-11-30", "time": "2026年11月30日 19:49", "text": "（一）【运维-海南公车】……"}]
```

粘贴文本或腾讯文档时由 Agent 手工整理，最少保留 `date` 与 `text`。

## items.json（Agent 产出，build_plan.py 校验）

```json
[{"date": "2026-11-16", "topic": "陕西消防标书", "item": "陕西消防标书：……", "hours": null}]
```

- `topic` 必须是 `config.tasks` 的键；未匹配先写 `__UNMATCHED__`，由 build_plan 归入兜底并在清单里单列。
- `item` 不得含 `|`（会破坏 markdown 表格），脚本会自动替换为 `/`。
- 同一 `(topic, date)` 只能一条。

## changes.json（阶段 6 用）

```json
[{"topic": "海南公车", "date": "11-04", "from": 5, "to": 4}]
```

`from` 用于在列表里精确定位记录（页面显示形如 `11-04 5h`）；`to` 为目标工时，支持 0.5 精度。
