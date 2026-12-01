# 通勤渡轮票推荐特征切换数据与决策约定

业务回执含 `recommend-fare` 的结果、各阶段来源版本及隔离计数。

## 请求与状态

查询由 `POST /api/recommend-fare` 或 CLI 的 `recommend-fare` 命令接收。请求示例位于 `sample_data/request.json`。`at` 是观察时刻，接受带时区 ISO 8601。省略时采用服务器 UTC 当前时间。

请求带 `return_wharf` 时按一次往返通勤裁决：`wharf` 是去程起点，`return_wharf` 是返程起点，两端按同一 `walk_minutes` 上限解析各自票群。省略 `return_wharf` 时保持单程推荐。

每个来源版本为不可变快照。`replace` 全量替换，`delta` 依据 `expected` 指定的上一版本应用记录级修改。`operation=remove` 仅用于增量发布。`effective` 指定生效时间，多次操作同一时点时按提交顺序。撤销将旧版本重新激活，旧的发布活动和回执仍可查询。

`starts`（含）和 `ends`（不含）在版本内部限制单条记录的可见区间。无效区间、错误类型和重复 ID 会隔离。未明确允许部分发布时，存在隔离行会终止整个发布。

请求在同一个 SQLite 读快照内选取所有生效版本。各阶段回执记录直接上游的指纹，指纹由渠道、发布流水、来源内容、上游和当次阶段结果计算。

## 来源与业务规则

| 来源 | 字段（必填，问号为可选） | 使用方式 |
|---|---|---|
| `wharf_context` | `wharf` text, `zone` text, `minutes` integer, `available` flag | 区分码头的票群和闸机数据源，步行距离超限转售票窗口。往返请求同时解析返程码头。 |
| `feature_contract` | `zone` text, `current` text, `fallback` text, `ttl_minutes` integer, `old_ttl` integer, `support` terms | 根据码头契约声明主字段、前一版本以及各自 freshness 上限。 |
| `gate_watermarks` | `rider` text, `wharf` text, `version` text, `seen` instant, `trust` flag, `crowd` decimal, `trips` integer | 先过滤错码头、未来、过时和拒收记录，再按已观测版本取最新样本。 |
| `schema_bridge` | `version` text, `percent_scale` decimal, `trip_multiplier` integer, `enabled` flag | 按版本定义转换比例，使用冲突或越界的主版信号时改用兼容版。 |
| `fare_likelihood` | `zone` text, `fare` text, `price` decimal, `uses` integer, `max_crowd` decimal, `min_weekly` integer | 比较单次与周期票估计开支，拥堵信息不足时不外推长期票。`uses=2` 的票种是往返套票，一次购买覆盖往返两段；`uses=1` 的票种按段计价。 |
| `commute_offer` | `fare` text, `wallet` text, `sale` flag, `message` text, `wharf` text? | 按票组的当班可售和出票说明给出首选与兜底。`wharf` 限定出票窗口所在码头，缺省表示任意码头可用。 |

## 输出

`status=served` 表示已完成裁决。业务空集仍返回一份回执。`result.items` 为按业务顺序选出的对象，`result.reasons` 逐项说明排除或降级。缺失生效版本时返回 `unavailable`，写入遇到过期的 `expected` 返回 HTTP 409。

往返请求的结果是三种形态之一，一次只给一种：

- `plan=round_trip_pass`：两端同属一个票群且两端窗口都能出票时成立。一次出票，`total` 是覆盖往返两次行程的套票总价，`legs` 列出被覆盖的两段。
- `plan=two_singles`：套票不成立（票群不同、特征不足或某一端没有窗口）时改出的分段组合。`legs` 按每段分别计价并给出各自窗口与说明，`total` 为两段之和。
- `plan=unavailable`：任一段不可售。只给原因不给半段，`items` 为空，回退到人工窗口。

发布或撤销来源版本失败时保留上一版结果，已留存的回执仍可回查。

样例中混入缺字段、空区间和同 ID 上下游冲突。查询使用干净的有效行，隔离内容可通过来源历史回查。
