<script setup lang="ts">
import { ref } from 'vue'
import ChatWorkspace from '@/views/ChatWorkspace.vue'
import KnowledgeManager from '@/views/KnowledgeManager.vue'
import InterviewBook from '@/views/InterviewBook.vue'

const activeTab = ref<'chat' | 'knowledge' | 'interview'>('chat')
</script>

<template>
  <div class="flex h-screen flex-col overflow-hidden bg-slate-50">
    <header class="flex h-13 items-center justify-between border-b border-slate-200 bg-white px-5 py-2.5">
      <div class="flex items-center gap-3">
        <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white">
          CD
        </div>
        <div>
          <div class="text-sm font-bold text-slate-900">CDAgent</div>
          <div class="text-[11px] text-slate-500">Java · Python · 中间件离线诊断与架构顾问</div>
        </div>
      </div>

      <nav class="flex items-center gap-2">
        <button
          :class="[
            'rounded-lg px-3.5 py-1.5 text-xs font-medium transition',
            activeTab === 'chat' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
          ]"
          @click="activeTab = 'chat'"
        >
          诊断工作台
        </button>
        <button
          :class="[
            'rounded-lg px-3.5 py-1.5 text-xs font-medium transition',
            activeTab === 'knowledge' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
          ]"
          @click="activeTab = 'knowledge'"
        >
          知识库管理
        </button>
        <button
          :class="[
            'rounded-lg px-3.5 py-1.5 text-xs font-medium transition',
            activeTab === 'interview' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
          ]"
          @click="activeTab = 'interview'"
        >
          面试宝典
        </button>
      </nav>
    </header>

    <div class="flex-1 overflow-hidden">
      <ChatWorkspace v-show="activeTab === 'chat'" />
      <KnowledgeManager v-if="activeTab === 'knowledge'" />
      <InterviewBook v-if="activeTab === 'interview'" />
    </div>
  </div>
</template>
