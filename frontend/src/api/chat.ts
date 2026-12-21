import type { ChatMessageItem, ConversationItem } from '@/types/agent'
import { authFetch } from '@/utils/auth'

export interface StreamChatPayload {
  conversationId: number | null
  message: string
  kbIds?: number[]
  attachmentType?: 'none' | 'stacktrace' | 'config' | 'sql'
  attachmentText?: string
}

export async function fetchConversations(): Promise<ConversationItem[]> {
  const res = await authFetch('/api/v1/conversations')
  const json = await res.json()
  return json.data ?? []
}

export async function fetchMessages(conversationId: number): Promise<ChatMessageItem[]> {
  const res = await authFetch(`/api/v1/conversations/${conversationId}/messages`)
  const json = await res.json()
  const rows = json.data ?? []
  return rows.map((row: any) => ({
    id: row.id,
    role: row.role,
    content: row.content,
    attachmentType: row.attachmentType || 'none',
    attachmentText: row.attachmentText || '',
    traces: row.traceJson ? JSON.parse(row.traceJson) : []
  }))
}

export async function deleteConversationApi(conversationId: number): Promise<void> {
  await authFetch(`/api/v1/conversations/${conversationId}`, { method: 'DELETE' })
}

export async function streamChat(
  payload: StreamChatPayload,
  onEvent: (eventName: string, data: Record<string, any>) => void
): Promise<void> {
  const response = await authFetch('/api/v1/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream'
    },
    body: JSON.stringify(payload)
  })

  if (!response.ok || !response.body) {
    let errMsg = `流式请求失败: HTTP ${response.status}`
    try {
      const errJson = await response.json()
      if (errJson?.message) errMsg = errJson.message
    } catch {
      // ignore non-json error body
    }
    throw new Error(errMsg)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() ?? ''

    for (const block of blocks) {
      if (!block.trim()) continue
      let eventName = 'message'
      let dataStr = '{}'
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) {
          eventName = line.slice(6).trim()
        } else if (line.startsWith('data:')) {
          dataStr = line.slice(5).trim()
        }
      }
      try {
        onEvent(eventName, JSON.parse(dataStr))
      } catch {
        onEvent(eventName, { raw: dataStr })
      }
    }
  }
}
