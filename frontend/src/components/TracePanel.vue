<script setup lang="ts">
import type { TraceEvent } from '@/types/agent'

defineProps<{
  traces: TraceEvent[]
  streaming: boolean
}>()

function badgeColor(event: string): string {
  if (event === 'node_start' || event === 'node_end') return 'bg-indigo-100 text-indigo-700'
  if (event === 'tool_call' || event === 'tool_result') return 'bg-amber-100 text-amber-800'
  if (event === 'rag_retrieved') return 'bg-emerald-100 text-emerald-800'
  if (event === 'done') return 'bg-slate-200 text-slate-800'
  return 'bg-slate-100 text-slate-600'
}
</script>

<template>
  <aside class="flex h-full flex-col border-l border-slate-200 bg-white">
    <div class="flex items-center justify-between border-b border-slate-200 px-4 py-3">
      <div>
        <h3 class="text-sm font-semibold text-slate-800">Agent 执行轨迹</h3>
        <p class="text-xs text-slate-500">路由专家 · 混合 RAG · 离线诊断工具</p>
      </div>
      <span
        v-if="streaming"
        class="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700"
      >
        推理中...
      </span>
    </div>

    <div class="flex-1 space-y-3 overflow-y-auto p-4">
      <div v-if="traces.length === 0" class="rounded-lg border border-dashed border-slate-200 p-4 text-xs text-slate-500">
        发送问题后，这里会实时展示 Supervisor 路由结果、命中的领域知识片段与离线工具分析详情。
      </div>

      <div
        v-for="(item, idx) in traces"
        :key="idx"
        class="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs"
      >
        <div class="mb-1.5 flex items-center justify-between gap-2">
          <span :class="['rounded px-2 py-0.5 font-mono text-[11px] font-medium', badgeColor(item.event)]">
            {{ item.event }}
          </span>
          <span v-if="item.data?.durationMs !== undefined" class="text-[11px] text-slate-400">
            {{ item.data.durationMs }} ms
          </span>
        </div>

        <template v-if="item.event === 'node_start'">
          <div class="font-medium text-slate-700">{{ item.data.label }}</div>
          <div class="mt-0.5 text-slate-500">领域：{{ item.data.domain }}</div>
        </template>

        <template v-else-if="item.event === 'node_end'">
          <div class="text-slate-600">
            节点 <span class="font-mono">{{ item.data.node }}</span> 完成
            <span v-if="item.data.routedDomains">
              → 路由至 <strong>{{ item.data.routedDomains.join(', ') }}</strong>
            </span>
          </div>
        </template>

        <template v-else-if="item.event === 'tool_call'">
          <div class="font-medium text-amber-900">调用工具：{{ item.data.toolName }}</div>
          <div class="mt-0.5 text-slate-600">{{ item.data.inputSummary }}</div>
        </template>

        <template v-else-if="item.event === 'tool_result'">
          <div class="font-medium text-slate-800">{{ item.data.summary }}</div>
          <ul v-if="Array.isArray(item.data.findings)" class="mt-1 list-disc space-y-1 pl-4 text-slate-600">
            <li v-for="(f, fi) in item.data.findings" :key="fi">
              {{ typeof f === 'string' ? f : `[${f.level}] ${f.item}: ${f.detail}` }}
            </li>
          </ul>
        </template>

        <template v-else-if="item.event === 'rag_retrieved'">
          <div class="mb-1 font-medium text-emerald-900">
            命中 {{ item.data.chunks?.length || 0 }} 条知识切片
          </div>
          <div
            v-for="(c, ci) in item.data.chunks || []"
            :key="ci"
            class="mt-1.5 rounded border border-emerald-100 bg-white p-2"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="font-medium text-slate-700">{{ c.title }}</span>
              <span class="font-mono text-[11px] text-emerald-700">{{ c.score }}</span>
            </div>
            <p class="mt-1 line-clamp-3 text-[11px] text-slate-500">{{ c.snippet }}</p>
          </div>
        </template>

        <template v-else-if="item.event === 'done'">
          <div class="text-slate-600">
            模式：<span class="font-mono">{{ item.data.mode }}</span> · 向量库：<span class="font-mono">{{
              item.data.vectorBackend
            }}</span>
          </div>
        </template>
      </div>
    </div>
  </aside>
</template>
