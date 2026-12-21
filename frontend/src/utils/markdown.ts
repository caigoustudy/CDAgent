import DOMPurify from 'dompurify'
import { marked } from 'marked'

/**
 * 将 Markdown 安全渲染为 HTML，使用 DOMPurify 拦截 XSS 注入。
 */
export function renderSafeMarkdown(content?: string | null): string {
  const rawHtml = marked.parse(content || '', { async: false }) as string
  return DOMPurify.sanitize(rawHtml)
}
