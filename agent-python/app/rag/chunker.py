"""面向技术文档与代码块的 Markdown 结构化切分器。"""

from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass
class TextChunk:
    chunk_index: int
    heading: str
    content: str


_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+)$")


def split_markdown_with_code(
    text: str,
    max_chars: int = 900,
    overlap_lines: int = 2,
) -> list[TextChunk]:
    """按标题层级切分 Markdown，同时保证 ``` 代码块不被截断在中间。"""
    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_heading = "正文"
    current_lines: list[str] = []
    in_code_block = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            current_lines.append(line)
            continue

        if not in_code_block:
            match = _HEADING_RE.match(stripped)
            if match:
                if current_lines:
                    sections.append((current_heading, current_lines))
                    current_lines = []
                current_heading = match.group(2).strip()
                current_lines.append(line)
                continue

        current_lines.append(line)

    if current_lines:
        sections.append((current_heading, current_lines))

    chunks: list[TextChunk] = []
    idx = 0
    for heading, sec_lines in sections:
        sec_text = "\n".join(sec_lines).strip()
        if not sec_text:
            continue
        if len(sec_text) <= max_chars:
            chunks.append(TextChunk(chunk_index=idx, heading=heading, content=sec_text))
            idx += 1
            continue

        # 超长段落按行安全聚合，代码块作为原子块避免截断
        buf: list[str] = []
        buf_len = 0
        code_open = False
        for line in sec_lines:
            if line.strip().startswith("```"):
                code_open = not code_open
            buf.append(line)
            buf_len += len(line) + 1
            if buf_len >= max_chars and not code_open:
                chunks.append(
                    TextChunk(
                        chunk_index=idx,
                        heading=heading,
                        content="\n".join(buf).strip(),
                    )
                )
                idx += 1
                buf = buf[-overlap_lines:] if overlap_lines > 0 else []
                buf_len = sum(len(x) + 1 for x in buf)
        if buf:
            content = "\n".join(buf).strip()
            if content:
                chunks.append(TextChunk(chunk_index=idx, heading=heading, content=content))
                idx += 1

    return chunks
