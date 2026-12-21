-- CDAgent MySQL 8 初始化脚本
CREATE DATABASE IF NOT EXISTS `agent_platform`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `agent_platform`;

-- 1. 会话表
CREATE TABLE IF NOT EXISTS `t_conversation` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '会话ID',
  `title` VARCHAR(200) NOT NULL DEFAULT '新对话' COMMENT '会话标题',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_updated_at` (`updated_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='对话会话表';

-- 2. 消息表
CREATE TABLE IF NOT EXISTS `t_message` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '消息ID',
  `conversation_id` BIGINT NOT NULL COMMENT '所属会话ID',
  `role` VARCHAR(20) NOT NULL COMMENT '角色: user / assistant',
  `content` LONGTEXT NOT NULL COMMENT '消息正文',
  `attachment_type` VARCHAR(32) DEFAULT NULL COMMENT '附件类型: stacktrace / config / sql',
  `attachment_text` LONGTEXT DEFAULT NULL COMMENT '离线粘贴的日志/配置/代码内容',
  `trace_json` JSON DEFAULT NULL COMMENT 'Agent路由、检索与工具调用轨迹',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_conv_created` (`conversation_id`, `created_at`),
  CONSTRAINT `fk_msg_conv` FOREIGN KEY (`conversation_id`) REFERENCES `t_conversation` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='对话消息表';

-- 3. 知识库表
CREATE TABLE IF NOT EXISTS `t_knowledge_base` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '知识库ID',
  `name` VARCHAR(120) NOT NULL COMMENT '知识库名称',
  `domain` VARCHAR(32) NOT NULL COMMENT '领域标签: java / python / middleware / general',
  `description` VARCHAR(500) DEFAULT '' COMMENT '描述',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_kb_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='领域知识库表';

-- 4. 文档表
CREATE TABLE IF NOT EXISTS `t_document` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '文档ID',
  `kb_id` BIGINT NOT NULL COMMENT '所属知识库ID',
  `title` VARCHAR(255) NOT NULL COMMENT '文档标题/文件名',
  `file_path` VARCHAR(500) DEFAULT '' COMMENT '本地存储路径',
  `doc_type` VARCHAR(32) NOT NULL DEFAULT 'markdown' COMMENT '文档类型: markdown / code / runbook / config',
  `status` VARCHAR(20) NOT NULL DEFAULT 'PENDING' COMMENT '状态: PENDING / INDEXING / READY / FAILED',
  `chunk_count` INT NOT NULL DEFAULT 0 COMMENT 'Milvus 切片数量',
  `error_msg` VARCHAR(1000) DEFAULT NULL COMMENT '失败原因',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_doc_kb` (`kb_id`),
  CONSTRAINT `fk_doc_kb` FOREIGN KEY (`kb_id`) REFERENCES `t_knowledge_base` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='知识库文档表';

-- 初始化默认领域知识库
INSERT IGNORE INTO `t_knowledge_base` (`name`, `domain`, `description`) VALUES
  ('Java 生态与 JVM 排障库', 'java', 'Spring Boot、JVM/GC 调优、Arthas 诊断、Maven 依赖排查'),
  ('Python 生态与异步架构库', 'python', 'FastAPI、asyncio、Celery、依赖环境与性能优化'),
  ('主流中间件诊断与调优库', 'middleware', 'MySQL、Redis、Kafka、RabbitMQ、ES、Nginx 排障与规范');

-- 5. 面试宝典题库表
CREATE TABLE IF NOT EXISTS `t_interview_question` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '题目ID',
  `question` VARCHAR(500) NOT NULL COMMENT '面试题目',
  `category` VARCHAR(32) NOT NULL DEFAULT 'general' COMMENT '技术分类: java / python / mysql / redis / kafka / nginx / distributed / general',
  `difficulty` VARCHAR(16) NOT NULL DEFAULT 'medium' COMMENT '难度: easy / medium / hard',
  `tags` VARCHAR(500) DEFAULT '' COMMENT '逗号分隔的核心考点标签',
  `detailed_analysis` LONGTEXT NOT NULL COMMENT '详细解析版 (Markdown)',
  `recite_answer` LONGTEXT NOT NULL COMMENT '面试背诵版答案 (Markdown)',
  `mastery_status` VARCHAR(20) NOT NULL DEFAULT 'TODO' COMMENT '掌握状态: TODO / REVIEWING / MASTERED',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_iq_category` (`category`),
  KEY `idx_iq_mastery` (`mastery_status`),
  KEY `idx_iq_updated` (`updated_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='个人面试宝典题库表';
