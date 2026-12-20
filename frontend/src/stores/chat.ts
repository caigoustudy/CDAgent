import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  deleteConversationApi,
  fetchConversations,
  fetchMessages,
  streamChat
} from '@/api/chat'
import type { ChatMessageItem, ConversationItem, TraceEvent } from '@/types/agent'

export const useChatStore = defineStore('chat', () => {
  const conversations = ref<ConversationItem[]>([])
  const activeConversationId = ref<number | null>(null)
  const messages = ref<ChatMessageItem[]>([])
  const activeTraces = ref<TraceEvent[]>([])
  const streaming = ref(false)
  const errorMessage = ref('')

  async function loadConversations() {
    try {
      conversations.value = await fetchConversations()
    } catch {
      conversations.value = []
    }
  }

  async function selectConversation(id: number) {
    activeConversationId.value = id
    errorMessage.value = ''
    try {
      messages.value = await fetchMessages(id)
      const lastAssistant = [...messages.value].reverse().find((m) => m.role === 'assistant')
      activeTraces.value = lastAssistant?.traces ?? []
    } catch {
      messages.value = []
      activeTraces.value = []
    }
  }

  function startNewConversation() {
    activeConversationId.value = null
    messages.value = []
    activeTraces.value = []
    errorMessage.value = ''
  }

  async function removeConversation(id: number) {
    await deleteConversationApi(id)
    if (activeConversationId.value === id) {
      startNewConversation()
    }
    await loadConversations()
  }

  async function sendMessage(params: {
    message: string
    kbIds?: number[]
    attachmentType?: 'none' | 'stacktrace' | 'config' | 'sql'
    attachmentText?: string
  }) {
    if (!params.message.trim() || streaming.value) return
    errorMessage.value = ''
    streaming.value = true

    messages.value.push({
      role: 'user',
      content: params.message,
      attachmentType: params.attachmentType ?? 'none',
      attachmentText: params.attachmentText ?? ''
    })

    const assistantMsg: ChatMessageItem = {
      role: 'assistant',
      content: '',
      traces: []
    }
    messages.value.push(assistantMsg)
    activeTraces.value = assistantMsg.traces!

    try {
      await streamChat(
        {
          conversationId: activeConversationId.value,
          message: params.message,
          kbIds: params.kbIds ?? [],
          attachmentType: params.attachmentType ?? 'none',
          attachmentText: params.attachmentText ?? ''
        },
        (eventName, data) => {
          if (eventName === 'meta' && data.conversationId) {
            activeConversationId.value = Number(data.conversationId)
          } else if (eventName === 'token') {
            assistantMsg.content += data.content ?? ''
          } else if (eventName === 'error') {
            errorMessage.value = data.message || '执行出错'
          } else {
            const trace: TraceEvent = {
              event: eventName,
              data,
              timestamp: Date.now()
            }
            assistantMsg.traces?.push(trace)
            activeTraces.value = [...(assistantMsg.traces ?? [])]
          }
        }
      )
      await loadConversations()
    } catch (err: any) {
      errorMessage.value = err?.message || '连接后端网关失败，请确认 Java (:8080) 与 Python (:8001) 服务已启动'
    } finally {
      streaming.value = false
    }
  }

  return {
    conversations,
    activeConversationId,
    messages,
    activeTraces,
    streaming,
    errorMessage,
    loadConversations,
    selectConversation,
    startNewConversation,
    removeConversation,
    sendMessage
  }
})
