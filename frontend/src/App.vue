<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import ChatWorkspace from '@/views/ChatWorkspace.vue'
import KnowledgeManager from '@/views/KnowledgeManager.vue'
import InterviewBook from '@/views/InterviewBook.vue'
import {
  clearAuthToken,
  fetchAuthStatus,
  loginWithPassword,
  setUnauthorizedHandler
} from '@/utils/auth'

const activeTab = ref<'chat' | 'knowledge' | 'interview'>('chat')

const authChecking = ref(true)
const authEnabled = ref(false)
const authenticated = ref(false)
const passwordInput = ref('')
const loginLoading = ref(false)
const loginError = ref('')

async function checkAuth() {
  authChecking.value = true
  try {
    const status = await fetchAuthStatus()
    authEnabled.value = status.authEnabled
    authenticated.value = status.authenticated
  } catch {
    // 后端未启动时允许展示界面，便于排查
    authEnabled.value = false
    authenticated.value = true
  } finally {
    authChecking.value = false
  }
}

onMounted(() => {
  setUnauthorizedHandler(() => {
    authEnabled.value = true
    authenticated.value = false
    ElMessage.warning('登录状态已失效，请重新输入访问密码')
  })
  checkAuth()
})

async function handleLogin() {
  if (!passwordInput.value.trim()) {
    loginError.value = '请输入访问密码'
    return
  }
  loginLoading.value = true
  loginError.value = ''
  try {
    await loginWithPassword(passwordInput.value)
    authenticated.value = true
    passwordInput.value = ''
    ElMessage.success('验证通过')
  } catch (err: any) {
    loginError.value = err?.message || '密码错误'
  } finally {
    loginLoading.value = false
  }
}

function handleLogout() {
  clearAuthToken()
  authenticated.value = false
  ElMessage.success('已退出登录')
}
</script>

<template>
  <!-- 鉴权状态初始化 -->
  <div v-if="authChecking" class="flex h-screen items-center justify-center bg-slate-50 text-xs text-slate-500">
    正在校验访问状态...
  </div>

  <!-- 云服务器个人访问密码锁屏页 -->
  <div
    v-else-if="authEnabled && !authenticated"
    class="flex h-screen items-center justify-center bg-slate-50 p-4"
  >
    <div class="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">
      <div class="flex items-center gap-3">
        <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-sm font-bold text-white">
          CD
        </div>
        <div>
          <div class="text-base font-bold text-slate-900">CDAgent</div>
          <div class="text-xs text-slate-500">个人云端诊断与面试宝典</div>
        </div>
      </div>

      <p class="mt-5 text-xs leading-relaxed text-slate-600">
        当前实例已开启访问保护，请输入在服务端 <code class="rounded bg-slate-100 px-1 py-0.5">.env</code> 中配置的访问密码。
      </p>

      <div class="mt-4 space-y-3">
        <el-input
          v-model="passwordInput"
          type="password"
          show-password
          placeholder="请输入访问密码"
          @keyup.enter="handleLogin"
        />
        <div v-if="loginError" class="text-xs text-rose-600">{{ loginError }}</div>
        <el-button type="primary" class="w-full" :loading="loginLoading" @click="handleLogin">
          进入工作台
        </el-button>
      </div>
    </div>
  </div>

  <!-- 主应用界面 -->
  <div v-else class="flex h-screen flex-col overflow-hidden bg-slate-50">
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
        <button
          v-if="authEnabled"
          class="ml-2 rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-600 transition hover:bg-slate-100"
          @click="handleLogout"
        >
          退出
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
