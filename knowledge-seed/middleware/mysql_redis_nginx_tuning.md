# 主流中间件（MySQL / Redis / Kafka / Nginx）诊断与调优手册

## 1. MySQL 慢查询与索引失效

### EXPLAIN 重点关注字段
- `type`：尽量达到 `ref` / `range` / `eq_ref`，避免大表 `ALL`（全表扫描）。
- `Extra`：警惕 `Using filesort`（额外排序）、`Using temporary`（临时表）。

### 常见索引失效场景
1. 对索引列使用函数或表达式（如 `DATE(create_time) = '2026-01-01'`）。
2. 隐式类型转换（如 `varchar` 列传入数字条件）。
3. 联合索引违反最左前缀原则，或范围查询（`>` / `<`）后的列无法走索引。
4. `LIKE '%keyword'` 左模糊匹配。

## 2. Redis 大 Key、热 Key 与缓存三剑客

- **只读诊断命令**：
  ```bash
  redis-cli --bigkeys
  redis-cli --hotkeys
  redis-cli INFO memory
  ```
- **缓存穿透**：查询不存在的数据 -> 布隆过滤器 + 空值短 TTL 缓存。
- **缓存击穿**：热点 Key 过期瞬间高并发打穿 DB -> 互斥锁重建或逻辑过期。
- **缓存雪崩**：大量 Key 同时过期 -> TTL 增加随机抖动 + 多级缓存 + 熔断降级。
- **禁用高危命令**：生产环境避免执行 `KEYS *`（改用 `SCAN`）、`FLUSHALL`、`FLUSHDB`。

## 3. Nginx 502 / 504 常见根因

- **502 Bad Gateway**：上游应用未启动、端口不匹配、上游进程崩溃或连接池打满。
- **504 Gateway Timeout**：上游处理时间超过 `proxy_read_timeout`（默认 60s），需结合后端慢接口与 `proxy_connect_timeout` / `proxy_read_timeout` 联合排查。
- **SSE 流式代理必配项**：
  ```nginx
  proxy_http_version 1.1;
  proxy_set_header Connection "";
  proxy_buffering off;
  proxy_cache off;
  chunked_transfer_encoding on;
  ```
