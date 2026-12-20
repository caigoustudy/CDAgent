<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { marked } from 'marked'
import { useChatStore } from '@/stores/chat'
import TracePanel from '@/components/TracePanel.vue'

const store = useChatStore()
const inputMessage = ref('')
const attachmentType = ref<'none' | 'stacktrace' | 'config' | 'sql'>('none')
const attachmentText = ref('')

const quickSamples = [
  {
    label: 'Java HikariCP 连接池耗尽',
    message: 'Spring Boot 报 HikariPool Connection is not available，怎么结合 Arthas 排查？',
    attachmentType: 'stacktrace' as const,
    attachmentText:
      'java.sql.SQLTransientConnectionException: HikariPool-1 - Connection is not available, request timed out after 30000ms.\n\tat com.zaxxer.hikari.pool.HikariPool.createTimeoutException(HikariPool.java:696)\n\tat com.example.order.OrderService.createOrder(OrderService.java:88)'
  },
  {
    label: 'Nginx SSE 代理静态检查',
    message: '帮我检查这份 Nginx 流式接口代理配置有没有 504 或缓冲问题',
    attachmentType: 'config' as const,
    attachmentText:
      'server {\n  listen 80;\n  location /api/v1/chat/stream {\n    proxy_pass http://127.0.0.1:8080;\n  }\n}'
  },
  {
    label: 'FastAPI 异步阻塞排查',
    message: 'FastAPI 异步接口并发上来后整体卡顿超时，常见根因是什么？',
    attachmentType: 'none' as const,
    attachmentText: ''
  }
]

onMounted(() => {
  store.loadConversations()
})

function renderMarkdown(content: string): string {
  return marked.parse(content || '', { async: false }) as string
}

function applySample(sample: (typeof quickSamples)[number]) {
  inputMessage.value = sample.message
  attachmentType.value = sample.attachmentType
  attachmentText.value = sample.attachmentText
}

async function handleSend() {
  const msg = inputMessage.value.trim()
  if (!msg) return
  const type = attachmentType.value
  const text = attachmentText.value.trim()
  inputMessage.value = ''
  attachmentText.value = ''
  attachmentType.value = 'none'
  await store.sendMessage({
    message: msg,
    attachmentType: type,
    attachmentText: text
  })
}
</script>

<template>
  <div class="grid h-full grid-cols-[240px_1fr_340px] overflow-hidden">
    <!-- 左侧会话栏 -->
    <aside class="flex flex-col border-r border-slate-200 bg-white">
      <div class="border-b border-slate-200 p-3">
        <el-button type="primary" class="w-full" @click="store.startNewConversation()">
          + 新建诊断会话
        </el-button>
      </div>
      <div class="flex-1 space-y-1 overflow-y-auto p-2">
        <div
          v-for="conv in store.conversations"
          :key="conv.id"
          :class="[
            'group flex cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-xs transition',
            store.activeConversationId === conv.id
              ? 'bg-indigo-50 font-medium text-indigo-700'
              : 'text-slate-700 hover:bg-slate-100'
          ]"
          @click="store.selectConversation(conv.id)"
        >
          <span class="truncate">{{ conv.title }}</span>
          <button
            class="hidden text-slate-400 hover:text-rose-600 group-hover:inline"
            @click.stop="store.removeConversation(conv.id)"
          >
            删
          </button>
        </div>
        <div v-if="store.conversations.length === 0" class="px-3 py-6 text-center text-xs text-slate-400">
          暂无历史会话
        </div>
      </div>
    </aside>

    <!-- 中间对话与诊断输入区 -->
    <main class="flex h-full flex-col overflow-hidden bg-slate-50">
      <div class="flex-1 space-y-4 overflow-y-auto p-5">
        <div v-if="store.messages.length === 0" class="mx-auto max-w-2xl pt-8">
          <h2 class="text-xl font-semibold text-slate-800">CDAgent 全栈研发与中间件诊断工作台</h2>
          <p class="mt-1 text-sm text-slate-500">
            覆盖 Java / Python / MySQL / Redis / Kafka / Nginx 离线排障与架构问答，支持粘贴报错堆栈与配置静态巡检。
          </p>
          <div class="mt-5 grid grid-cols-1 gap-3 md:grid-cols-3">
            <button
              v-for="sample in quickSamples"
              :key="sample.label"
              class="rounded-xl border border-slate-200 bg-white p-3.5 text-left transition hover:border-indigo-300 hover:shadow-sm"
              @click="applySample(sample)"
            >
              <div class="text-xs font-semibold text-indigo-700">{{ sample.label }}</div>
              <div class="mt-1 line-clamp-2 text-xs text-slate-500">{{ sample.message }}</div>
            </button>
          </div>
        </div>

        <div
          v-for="(msg, idx) in store.messages"
          :key="idx"
          :class="['flex', msg.role === 'user' ? 'justify-end' : 'justify-start']"
        >
          <div
            :class="[
              'max-w-3xl rounded-2xl px-4 py-3 text-sm shadow-sm',
              msg.role === 'user'
                ? 'bg-indigo-600 text-white'
                : 'border border-slate-200 bg-white text-slate-800'
            ]"
            @click="msg.traces && (store.activeTraces = msg.traces)"
          >
            <div v-if="msg.role === 'user'" class="whitespace-pre-wrap">{{ msg.content }}</div>
            <div v-else class="markdown-body leading-relaxed" v-html="renderMarkdown(msg.content)" />

            <div
              v-if="msg.attachmentText"
              class="mt-2 rounded bg-black/15 p-2 font-mono text-xs opacity-90"
            >
              [附带 {{ msg.attachmentType }} · {{ msg.attachmentText.length }} 字符]
            </div>
          </div>
        </div>

        <el-alert
          v-if="store.errorMessage"
          type="error"
          :title="store.errorMessage"
          :closable="false"
          show-icon
        />
      </div>

      <!-- 底部输入面板 -->
      <div class="border-t border-slate-200 bg-white p-4">
        <div class="mb-2 flex items-center gap-2 text-xs text-slate-600">
          <span>离线诊断附件：</span>
          <el-radio-group v-model="attachmentType" size="small">
            <el-radio-button value="none">无</el-radio-button>
            <el-radio-button value="stacktrace">报错堆栈</el-radio-button>
            <el-radio-button value="config">配置文件</el-radio-button>
            <el-radio-button value="sql">慢 SQL / EXPLAIN</el-radio-button>
          </el-radio-group>
        </div>

        <el-input
          v-if="attachmentType !== 'none'"
          v-model="attachmentText"
          type="textarea"
          :rows="3"
          placeholder="粘贴 Java/Python 报错堆栈、application.yml / nginx.conf 或慢 SQL..."
          class="mb-2 font-mono text-xs"
        />

        <div class="flex gap-2">
          <el-input
            v-model="inputMessage"
            type="textarea"
            :rows="2"
            placeholder="输入你的 Java / Python / 中间件问题，Ctrl + Enter 发送..."
            @keydown.ctrl.enter.prevent="handleSend"
          />
          <el-button
            type="primary"
            class="h-auto px-5"
            :loading="store.streaming"
            @click="handleSend"
          >
            发送
          </el-button>
        </div>
      </div>
    </main>

    <!-- 右侧 Agent 轨迹可视化面板 -->
    <TracePanel :traces="store.activeTraces" :streaming="store.streaming" />
  </div>
</template>
