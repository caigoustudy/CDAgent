# Python 生态与 FastAPI 异步避坑指南

## 1. FastAPI 中阻塞事件循环的典型问题

在 `async def` 路由中直接调用同步阻塞 IO（如 `requests.get`、`time.sleep`、同步 `pymysql`）会卡死整个 Uvicorn 事件循环，导致所有并发请求排队超时。

- **正确做法**：
  - 使用异步客户端：`httpx.AsyncClient`、`asyncio.sleep`、`aiomysql`/`asyncpg`。
  - 若必须调用同步 SDK，将路由定义为普通 `def`（FastAPI 会自动放入线程池执行），或显式使用 `await asyncio.to_thread(blocking_fn, ...)`。

## 2. 异步任务与连接池管理

- 在 FastAPI `lifespan` 上下文中统一初始化与关闭全局 `httpx.AsyncClient` / 数据库连接池，禁止在每次请求里新建连接池导致句柄泄漏。
- 后台耗时任务不要滥用 `BackgroundTasks` 跑重 CPU 任务；重计算或需要重试保证的任务应交由 Celery / Dramatiq / RQ 等任务队列。

## 3. 常见依赖冲突排查命令

```bash
# 检查当前虚拟环境依赖树与冲突
pip check
pip list --outdated
```
