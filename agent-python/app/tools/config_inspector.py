"""常见后端与中间件配置文件离线静态检查工具。"""

from __future__ import annotations

import re
from typing import Any

import yaml


def inspect_config(raw_text: str) -> dict[str, Any]:
    """对 Spring YAML / Nginx / Redis / MySQL 配置进行常见风险项扫描。"""
    findings: list[dict[str, str]] = []
    lower = raw_text.lower()

    # 1. 识别配置类型
    if "server {" in lower or "proxy_pass" in lower or "upstream " in lower:
        config_type = "nginx"
    elif "spring:" in lower or "hikari:" in lower or "server:" in lower:
        config_type = "spring-yaml"
    elif "maxmemory" in lower or "appendonly" in lower or "save " in lower:
        config_type = "redis"
    elif "innodb_" in lower or "max_connections" in lower:
        config_type = "mysql"
    else:
        config_type = "generic"

    # 2. 针对 Spring YAML 做结构化校验
    if config_type == "spring-yaml":
        try:
            parsed = yaml.safe_load(raw_text)
            if isinstance(parsed, dict):
                ds = parsed.get("spring", {}).get("datasource", {}) if isinstance(parsed.get("spring"), dict) else {}
                hikari = ds.get("hikari", {}) if isinstance(ds, dict) else {}
                if isinstance(hikari, dict):
                    max_pool = hikari.get("maximum-pool-size")
                    if isinstance(max_pool, int) and max_pool > 100:
                        findings.append(
                            {
                                "level": "WARN",
                                "item": "spring.datasource.hikari.maximum-pool-size",
                                "detail": f"当前值 {max_pool} 偏大，过高连接数会加剧数据库上下文切换与锁竞争，建议按 CPU 核心数评估。",
                            }
                        )
                    if "connection-timeout" not in hikari:
                        findings.append(
                            {
                                "level": "INFO",
                                "item": "spring.datasource.hikari.connection-timeout",
                                "detail": "未显式配置连接等待超时，建议根据接口 SLA 显式设置（如 10000ms）。",
                            }
                        )
        except yaml.YAMLError as exc:
            findings.append({"level": "ERROR", "item": "YAML 语法", "detail": f"YAML 解析失败: {exc}"})

    # 3. 针对 Nginx 配置检查
    if config_type == "nginx":
        if "proxy_pass" in lower and "proxy_read_timeout" not in lower:
            findings.append(
                {
                    "level": "INFO",
                    "item": "proxy_read_timeout",
                    "detail": "存在 proxy_pass 但未显式设置 proxy_read_timeout（默认 60s），长耗时或 SSE 接口易触发 504。",
                }
            )
        if ("sse" in lower or "stream" in lower) and "proxy_buffering off" not in lower:
            findings.append(
                {
                    "level": "WARN",
                    "item": "proxy_buffering",
                    "detail": "流式接口建议显式配置 `proxy_buffering off;` 防止响应被缓存积压。",
                }
            )

    # 4. 针对 Redis 配置检查
    if config_type == "redis":
        if "maxmemory-policy" not in lower:
            findings.append(
                {
                    "level": "WARN",
                    "item": "maxmemory-policy",
                    "detail": "未设置内存淘汰策略（默认 noeviction 写满会直接报错），缓存场景建议使用 allkeys-lru。",
                }
            )
        if re.search(r"bind\s+0\.0\.0\.0", lower) and "requirepass" not in lower:
            findings.append(
                {
                    "level": "HIGH",
                    "item": "安全风险",
                    "detail": "检测到绑定 0.0.0.0 且未见 requirepass，存在未授权访问风险。",
                }
            )

    # 5. 针对 MySQL 配置检查
    if config_type == "mysql":
        if "innodb_buffer_pool_size" not in lower:
            findings.append(
                {
                    "level": "INFO",
                    "item": "innodb_buffer_pool_size",
                    "detail": "未见缓冲池大小配置，独立数据库节点通常建议设为物理内存的 50%~70%。",
                }
            )

    # 6. 通用明文密钥提醒
    if re.search(r"(password|secret|api[_-]?key)\s*[:=]\s*['\"]?[^\s$'\"#]{6,}", lower):
        findings.append(
            {
                "level": "HIGH",
                "item": "敏感凭据",
                "detail": "检测到疑似明文密码或密钥，建议改用环境变量或配置中心加密注入。",
            }
        )

    if not findings:
        findings.append(
            {
                "level": "OK",
                "item": "基础巡检",
                "detail": f"已按 {config_type} 规则完成静态扫描，未发现高危配置项。",
            }
        )

    return {
        "configType": config_type,
        "findings": findings,
        "summary": f"识别为 {config_type} 配置，静态扫描输出 {len(findings)} 条检查项",
    }
