# CDAgent —— 全栈研发与中间件知识诊断 Agent 平台

面向 **Java 生态、Python 生态与主流中间件（MySQL / Redis / Kafka / ES / MQ / Nginx）** 的离线知识问答、报错堆栈解析、配置静态巡检与架构顾问平台。

## 架构概览

采用前后端分离 + 混合后端架构（Java 负责业务治理与网关，Python 负责多 Agent 编排与 RAG）：

- **`frontend/`**：Vue 3 + TypeScript + Vite + Element Plus + Tailwind CSS（流式对话、Agent 执行轨迹可视化、知识库管理）
- **`backend-java/`**：Spring Boot 3.4 + Java 21 + MyBatis-Plus + WebFlux（会话与消息持久化、知识库元数据、SSE 代理透传）
- **`agent-python/`**：FastAPI + LangGraph + PyMilvus + OpenAI 兼容协议（多领域专家路由、混合 RAG 检索、离线堆栈与配置分析工具）
- **`knowledge-seed/`**：Java / Python / 中间件首批排障与调优种子知识库
- **`docs/`**：架构契约文档与 MySQL 初始化 SQL

## 本地环境要求

- JDK 21+（Maven 本地仓库默认配置为 `E:\maven\repo`）
- Python 3.10+
- Node.js 20+
- 本机或容器化的 MySQL 8、Redis、Milvus 2.x（详见 `docker-compose.yml`）

## 快速启动

### 1. 配置本地环境变量（统一根目录 `.env`）
在项目根目录复制模板并填入本机 MySQL/Redis/Milvus 密码与 LLM API Key（`.env` 已被 `.gitignore` 忽略，不会上传仓库）：
```powershell
Copy-Item .env.example .env
```
Python 引擎与 Java 网关启动时都会**自动读取根目录 `.env`**，无需手动 export 环境变量。

### 2. 初始化数据库
在本机 MySQL 8 中执行建表脚本：
```bash
mysql -u root -p < docs/sql/init.sql
```

### 3. 启动 Python AI 编排引擎（默认端口 `8001`）
```powershell
cd agent-python
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### 4. 启动 Java 业务网关（默认端口 `8080`）
```powershell
cd backend-java
.\mvnw.cmd spring-boot:run
```

### 5. 启动 Web 前端（默认端口 `5173`）
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

访问 `http://localhost:5173` 即可使用。
