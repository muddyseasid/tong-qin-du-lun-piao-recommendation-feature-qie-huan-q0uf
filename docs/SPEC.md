# 通勤渡轮票推荐特征切换数据与决策约定

业务回执含 `recommend-fare` 的结果、各阶段来源版本及隔离计数。

## 请求与状态

查询由 `POST /api/recommend-fare` 或 CLI 的 `recommend-fare` 命令接收。请求示例位于 `sample_data/request.json`。`at` 是观察时刻，接受带时区 ISO 8601。省略时采用服务器 UTC 当前时间。

每个来源版本为不可变快照。`replace` 全量替换，`delta` 依据 `expected` 指定的上一版本应用记录级修改。`operation=remove` 仅用于增量发布。`effective` 指定生效时间，多次操作同一时点时按提交顺序。撤销将旧版本重新激活，旧的发布活动和回执仍可查询。

`starts`（含）和 `ends`（不含）在版本内部限制单条记录的可见区间。无效区间、错误类型和重复 ID 会隔离。未明确允许部分发布时，存在隔离行会终止整个发布。

请求在同一个 SQLite 读快照内选取所有生效版本。各阶段回执记录直接上游的指纹，指纹由渠道、发布流水、来源内容、上游和当次阶段结果计算。

## 来源与业务规则

| 来源 | 字段（必填，问号为可选） | 使用方式 |
|---|---|---|
| `wharf_context` | `wharf` text, `zone` text, `minutes` integer, `available` flag | 区分码头的票群和闸机数据源，步行距离超限转售票窗口。 |
| `feature_contract` | `zone` text, `current` text, `fallback` text, `ttl_minutes` integer, `old_ttl` integer, `support` terms | 根据码头契约声明主字段、前一版本以及各自 freshness 上限。 |
| `gate_watermarks` | `rider` text, `wharf` text, `version` text, `seen` instant, `trust` flag, `crowd` decimal, `trips` integer | 先过滤错码头、未来、过时和拒收记录，再按已观测版本取最新样本。 |
| `schema_bridge` | `version` text, `percent_scale` decimal, `trip_multiplier` integer, `enabled` flag | 按版本定义转换比例，使用冲突或越界的主版信号时改用兼容版。 |
| `fare_likelihood` | `zone` text, `fare` text, `price` decimal, `uses` integer, `max_crowd` decimal, `min_weekly` integer | 比较单次与周期票估计开支，拥堵信息不足时不外推长期票。 |
| `commute_offer` | `fare` text, `wallet` text, `sale` flag, `message` text | 按票组的当班可售和出票说明给出首选与兜底。 |

## 输出

`status=served` 表示已完成裁决。业务空集仍返回一份回执。`result.items` 为按业务顺序选出的对象，`result.reasons` 逐项说明排除或降级。缺失生效版本时返回 `unavailable`，写入遇到过期的 `expected` 返回 HTTP 409。

样例中混入缺字段、空区间和同 ID 上下游冲突。查询使用干净的有效行，隔离内容可通过来源历史回查。
