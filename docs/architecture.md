# CDAgent 架构与接口契约文档

## 1. 职责边界

- **Web 前端 (`frontend`)**：仅与 Java 网关 (`:8080`) 交互，负责流式消息渲染、Agent 执行轨迹折叠面板、知识库与文档管理。
- **Java 网关 (`backend-java`)**：负责 MySQL 业务数据持久化（会话、消息、知识库、文档）、文件落盘、Redis 缓存与限流、SSE 透传至 Python 引擎并在流结束后落库。
- **Python AI 引擎 (`agent-python`)**：负责 LangGraph 多专家编排、离线分析工具执行、Markdown/代码切分、Embedding 与 Milvus 检索。

## 2. 统一 SSE 事件协议

接口：`POST /api/v1/chat/stream`（Java 透传 Python `POST /internal/agent/chat/stream`）

请求体：
```json
{
  "conversationId": 1,
  "message": "Spring Boot 报 HikariPool Connection is not available，怎么排查？",
  "kbIds": [1, 2],
  "attachmentText": "可选：粘贴的报错堆栈或配置文件内容",
  "attachmentType": "stacktrace | config | sql | none"
}
```

响应头：`Content-Type: text/event-stream; charset=utf-8`

事件类型：
- `meta`: `{ "conversationId": 1, "messageId": 100 }`
- `node_start`: `{ "node": "supervisor", "label": "意图识别与专家路由", "domain": "routing" }`
- `rag_retrieved`: `{ "domain": "java", "chunks": [{ "docId": 1, "title": "...", "score": 0.89, "snippet": "..." }] }`
- `tool_call`: `{ "toolName": "analyze_stacktrace", "inputSummary": "..." }`
- `tool_result`: `{ "toolName": "analyze_stacktrace", "summary": "...", "findings": [] }`
- `node_end`: `{ "node": "java_expert", "durationMs": 420 }`
- `token`: `{ "content": "增量文本" }`
- `done`: `{ "citations": [], "domains": ["java", "middleware"], "mode": "llm|mock" }`
- `error`: `{ "code": "AGENT_ERROR", "message": "..." }`

## 3. 内部索引接口（Java -> Python）

- `POST /internal/rag/ingest`：提交文档文本或路径，由 Python 完成结构化切分并写入 Milvus。
- `DELETE /internal/rag/document/{doc_id}`：从 Milvus 删除指定文档的所有切片。
