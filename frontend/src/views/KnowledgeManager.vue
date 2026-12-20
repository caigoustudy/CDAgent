<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  createKnowledgeBase,
  deleteDocumentApi,
  fetchDocuments,
  fetchKnowledgeBases,
  uploadDocument
} from '@/api/knowledge'
import type { KnowledgeBaseItem, KnowledgeDocItem } from '@/types/agent'

const bases = ref<KnowledgeBaseItem[]>([])
const documents = ref<KnowledgeDocItem[]>([])
const selectedKbId = ref<number | undefined>(undefined)
const loading = ref(false)

const newKb = ref({ name: '', domain: 'middleware', description: '' })
const newDoc = ref({ kbId: 1, title: '', docType: 'markdown', content: '' })

async function refreshAll() {
  loading.value = true
  try {
    bases.value = await fetchKnowledgeBases()
    if (bases.value.length > 0 && !newDoc.value.kbId) {
      newDoc.value.kbId = bases.value[0].id
    }
    documents.value = await fetchDocuments(selectedKbId.value)
  } catch {
    ElMessage.warning('加载知识库失败，请确认 Java 网关与 MySQL 已启动')
  } finally {
    loading.value = false
  }
}

onMounted(refreshAll)

async function handleCreateKb() {
  if (!newKb.value.name.trim()) return
  await createKnowledgeBase(newKb.value)
  ElMessage.success('知识库创建成功')
  newKb.value = { name: '', domain: 'middleware', description: '' }
  await refreshAll()
}

async function handleUploadDoc() {
  if (!newDoc.value.title.trim() || !newDoc.value.content.trim()) {
    ElMessage.warning('请填写文档标题和正文')
    return
  }
  const doc = await uploadDocument(newDoc.value)
  if (doc?.status === 'READY') {
    ElMessage.success(`入库成功，共生成 ${doc.chunkCount} 个 Milvus 切片`)
  } else {
    ElMessage.error(`入库失败：${doc?.errorMsg || '未知错误'}`)
  }
  newDoc.value.title = ''
  newDoc.value.content = ''
  await refreshAll()
}

async function handleDeleteDoc(id: number) {
  await deleteDocumentApi(id)
  ElMessage.success('已删除文档及对应向量切片')
  await refreshAll()
}
</script>

<template>
  <div class="mx-auto grid h-full max-w-6xl grid-cols-1 gap-5 overflow-y-auto p-6 lg:grid-cols-3">
    <!-- 左侧：知识库列表 + 新建 -->
    <div class="space-y-4">
      <div class="rounded-xl border border-slate-200 bg-white p-4">
        <h3 class="text-sm font-semibold text-slate-800">领域知识库</h3>
        <div class="mt-3 space-y-2">
          <button
            v-for="kb in bases"
            :key="kb.id"
            :class="[
              'w-full rounded-lg border p-3 text-left text-xs transition',
              selectedKbId === kb.id
                ? 'border-indigo-500 bg-indigo-50'
                : 'border-slate-200 hover:bg-slate-50'
            ]"
            @click="
              selectedKbId = selectedKbId === kb.id ? undefined : kb.id;
              refreshAll();
            "
          >
            <div class="flex items-center justify-between">
              <span class="font-semibold text-slate-800">{{ kb.name }}</span>
              <span class="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
                {{ kb.domain }}
              </span>
            </div>
            <p class="mt-1 text-slate-500">{{ kb.description }}</p>
          </button>
        </div>
      </div>

      <div class="rounded-xl border border-slate-200 bg-white p-4">
        <h3 class="mb-3 text-sm font-semibold text-slate-800">新建知识库</h3>
        <div class="space-y-2.5">
          <el-input v-model="newKb.name" placeholder="知识库名称" size="small" />
          <el-select v-model="newKb.domain" class="w-full" size="small">
            <el-option label="Java 生态" value="java" />
            <el-option label="Python 生态" value="python" />
            <el-option label="中间件诊断" value="middleware" />
            <el-option label="通用架构" value="general" />
          </el-select>
          <el-input v-model="newKb.description" placeholder="一句话描述" size="small" />
          <el-button type="primary" size="small" class="w-full" @click="handleCreateKb">
            创建知识库
          </el-button>
        </div>
      </div>
    </div>

    <!-- 右侧：录入文档 + 文档切片列表 -->
    <div class="space-y-4 lg:col-span-2">
      <div class="rounded-xl border border-slate-200 bg-white p-4">
        <h3 class="mb-3 text-sm font-semibold text-slate-800">录入技术文档 / SOP（自动切分入库 Milvus）</h3>
        <div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <el-select v-model="newDoc.kbId" placeholder="选择目标知识库" size="small">
            <el-option v-for="kb in bases" :key="kb.id" :label="kb.name" :value="kb.id" />
          </el-select>
          <el-input v-model="newDoc.title" placeholder="文档标题（如 Kafka 消费积压排查手册）" size="small" />
        </div>
        <el-input
          v-model="newDoc.content"
          type="textarea"
          :rows="5"
          class="mt-2.5 font-mono text-xs"
          placeholder="粘贴 Markdown 文档、故障复盘或配置规范，支持保留代码块完整切分..."
        />
        <div class="mt-3 flex justify-end">
          <el-button type="primary" size="small" @click="handleUploadDoc">提交并构建向量索引</el-button>
        </div>
      </div>

      <div class="rounded-xl border border-slate-200 bg-white p-4">
        <div class="mb-3 flex items-center justify-between">
          <h3 class="text-sm font-semibold text-slate-800">已入库文档列表</h3>
          <el-button size="small" :loading="loading" @click="refreshAll">刷新</el-button>
        </div>
        <el-table :data="documents" size="small" stripe>
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column prop="title" label="标题" min-width="180" />
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'READY' ? 'success' : row.status === 'FAILED' ? 'danger' : 'warning'" size="small">
                {{ row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="chunkCount" label="切片数" width="80" />
          <el-table-column label="操作" width="80">
            <template #default="{ row }">
              <el-button type="danger" link size="small" @click="handleDeleteDoc(row.id)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>
  </div>
</template>
