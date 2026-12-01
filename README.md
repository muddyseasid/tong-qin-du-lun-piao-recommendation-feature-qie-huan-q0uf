> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 通勤渡轮票推荐特征切换

航线推荐服务按特征观测时点读取同步版本，缺少可信信号时使用保守票种。工程接收通勤渡轮卡片服务的客流、闸机与步行特征快照，生成附新旧特征来源与兜底原因的票种推荐回执。请求带 `return_wharf` 时按一次往返通勤给出唯一可执行的购票结果：两端同票群且都能出票时出往返套票，否则改出两张分别计价的单程票，任一段不可售则不给半段。

## 启动与演示

```sh
docker compose up -d --build --wait
docker compose exec -T app python -m ferrypass.cli demo
docker compose exec -T app python -m pytest -q
```

`demo` 顺序展示当前结果、发布变更、更新后的结果、撤销后的恢复以及脏数据退化。演示使用临时库，服务数据留在 Compose 卷。`docker compose down` 后可再次启动并查询已有回执。

## 查询及版本操作

```sh
curl -sS http://127.0.0.1:18424/health
curl -sS http://127.0.0.1:18424/api/recommend-fare -H 'Content-Type: application/json' --data-binary @sample_data/request.json
docker compose exec -T app python -m ferrypass.cli recommend-fare --input sample_data/degraded.json
docker compose exec -T app python -m ferrypass.cli history gate_watermarks
```

API 规格在 `/openapi.json`，交互文档在 `/docs`。版本发布和撤销文件位于 `sample_data/`，通过 `publish gate_watermarks sample_data/publish.json` 或 `rollback gate_watermarks sample_data/rollback.json` 提交。演示文件是固定日期的业务回放，查询换版后的情况要把请求的 `at` 改为相应生效时点。`review gate_watermarks sample_data/publish.json` 可在发布前查看实际变更行、隔离记录，以及每个属性的前后分布。`receipt <标识>` 按标识回查审计回执。

服务默认绑定到本机。接入共享环境时由调用方提供身份认证，并限制发布、撤销和回执读取权限。

`POST /api/channels/{channel}/browse` 可按当前有效版本、时间和字段检查来源记录。文本与布尔输入直接按字段名精确检索，数值和时间使用 `_minimum` 或 `_maximum`，列表用 `_has`。可配合 `limit`、`offset` 或上一页返回的 `next_after_id`。该接口面向维护者。

[字段与版本约定](docs/SPEC.md)
