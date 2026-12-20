"""Java / Python 报错堆栈离线解析器。"""

from __future__ import annotations

import re
from typing import Any


_JAVA_EXC_RE = re.compile(r"(?:Caused by:\s*)?([\w.$]+(?:Exception|Error))(?::\s*(.*))?")
_JAVA_FRAME_RE = re.compile(r"^\s*at\s+([\w.$<>]+)\(([^)]+)\)")
_PY_EXC_RE = re.compile(r"^([A-Za-z_][\w.]*(?:Error|Exception|Warning))(?::\s*(.*))?$")
_PY_FRAME_RE = re.compile(r'^\s*File\s+"([^"]+)",\s+line\s+(\d+),\s+in\s+(.+)$')


def analyze_stacktrace(raw_text: str) -> dict[str, Any]:
    """提取根因异常、语言类型、关键业务堆栈帧与初步排查建议。"""
    lines = [line.rstrip() for line in raw_text.splitlines() if line.strip()]
    is_python = any("Traceback (most recent call last):" in line for line in lines) or any(
        _PY_FRAME_RE.match(line) for line in lines
    )

    exceptions: list[dict[str, str]] = []
    frames: list[str] = []
    findings: list[str] = []

    if is_python:
        language = "python"
        for line in lines:
            fm = _PY_FRAME_RE.match(line)
            if fm:
                frames.append(f"{fm.group(1)}:{fm.group(2)} in {fm.group(3)}")
                continue
            em = _PY_EXC_RE.match(line.strip())
            if em:
                exceptions.append({"type": em.group(1), "message": (em.group(2) or "").strip()})
    else:
        language = "java"
        for line in lines:
            fm = _JAVA_FRAME_RE.match(line)
            if fm:
                frames.append(f"{fm.group(1)}({fm.group(2)})")
                continue
            em = _JAVA_EXC_RE.search(line)
            if em and ("Exception" in em.group(1) or "Error" in em.group(1)):
                exceptions.append({"type": em.group(1), "message": (em.group(2) or "").strip()})

    root_cause = exceptions[-1] if exceptions else {"type": "Unknown", "message": "未匹配到标准异常头"}
    joined = raw_text.lower()

    if "outofmemoryerror" in joined:
        findings.append("命中 JVM OOM：建议检查堆大小配置、Dump 分析大对象及是否存在未释放集合/ThreadLocal。")
    if "hikaripool" in joined or "connection is not available" in joined:
        findings.append("命中数据库连接池耗尽：排查长事务、事务内远程调用及慢 SQL 占用连接。")
    if "deadlock" in joined:
        findings.append("命中死锁关键字：建议使用 jstack / Arthas `thread -b` 或数据库 `SHOW ENGINE INNODB STATUS` 定位锁环。")
    if "event loop is closed" in joined or "coroutine" in joined:
        findings.append("命中 Python 异步事件循环问题：检查是否在 async 函数中混用同步阻塞调用或重复创建循环。")
    if "timeout" in joined or "timed out" in joined:
        findings.append("命中超时类异常：核对下游中间件连接超时、读写超时及 Nginx/网关超时阶梯配置。")

    if not findings:
        findings.append("已提取异常链与堆栈帧，建议结合对应业务代码行与知识库规则进一步排查。")

    return {
        "language": language,
        "rootCause": root_cause,
        "exceptionChain": exceptions[:6],
        "topFrames": frames[:8],
        "findings": findings,
        "summary": f"识别为 {language.upper()} 堆栈，根因异常：{root_cause['type']}（提取 {len(frames)} 个堆栈帧）",
    }
