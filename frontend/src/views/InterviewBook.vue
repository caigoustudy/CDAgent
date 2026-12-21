<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { renderSafeMarkdown } from '@/utils/markdown'
import {
  deleteInterviewQuestion,
  fetchInterviewQuestions,
  generateInterviewQuestion,
  regenerateInterviewQuestion,
  updateInterviewQuestion
} from '@/api/interview'
import type { InterviewQuestionItem, MasteryStatus } from '@/types/agent'

const CATEGORY_OPTIONS = [
  { label: 'Java', value: 'java' },
  { label: 'Python', value: 'python' },
  { label: 'MySQL', value: 'mysql' },
  { label: 'Redis', value: 'redis' },
  { label: 'Kafka / MQ', value: 'kafka' },
  { label: '中间件 / 分布式', value: 'middleware' },
  { label: '运维 / Linux / K8s', value: 'devops' },
  { label: '通用架构', value: 'general' }
]

const DIFFICULTY_OPTIONS = [
  { label: '简单 (Easy)', value: 'easy' },
  { label: '中等 (Medium)', value: 'medium' },
  { label: '困难 (Hard)', value: 'hard' }
]

const MASTERY_OPTIONS: { label: string; value: MasteryStatus; type: 'info' | 'warning' | 'success' }[] = [
  { label: '待背诵', value: 'TODO', type: 'info' },
  { label: '复习中', value: 'REVIEWING', type: 'warning' },
  { label: '已掌握', value: 'MASTERED', type: 'success' }
]

const questions = ref<InterviewQuestionItem[]>([])
const selectedId = ref<number | null>(null)
const listLoading = ref(false)

// 筛选条件
const filterCategory = ref('')
const filterDifficulty = ref('')
const filterMastery = ref('')
const filterKeyword = ref('')

// 右侧详情状态
const activeAnswerTab = ref<'detailed' | 'recite'>('detailed')
const hideAnswerForQuiz = ref(false)
const isEditing = ref(false)
const savingEdit = ref(false)
const regenerating = ref(false)

const editForm = ref({
  question: '',
  category: 'general',
  difficulty: 'medium',
  tags: '',
  detailedAnalysis: '',
  reciteAnswer: ''
})

// 新增题目弹窗
const addDialogVisible = ref(false)
const generating = ref(false)
const newForm = ref({
  question: '',
  category: '',
  difficulty: ''
})

const selectedQuestion = computed(() =>
  questions.value.find((item) => item.id === selectedId.value) ?? null
)

const stats = computed(() => {
  const total = questions.value.length
  const todo = questions.value.filter((q) => q.masteryStatus === 'TODO').length
  const reviewing = questions.value.filter((q) => q.masteryStatus === 'REVIEWING').length
  const mastered = questions.value.filter((q) => q.masteryStatus === 'MASTERED').length
  return { total, todo, reviewing, mastered }
})

const renderedDetailedHtml = computed(() => {
  const raw = selectedQuestion.value?.detailedAnalysis || '*暂无详细解析*'
  return renderSafeMarkdown(raw)
})

const renderedReciteHtml = computed(() => {
  const raw = selectedQuestion.value?.reciteAnswer || '*暂无背诵版答案*'
  return renderSafeMarkdown(raw)
})

function splitTags(tags?: string): string[] {
  if (!tags) return []
  return tags
    .split(/[,，]/)
    .map((t) => t.trim())
    .filter(Boolean)
}

function getCategoryLabel(val: string): string {
  const found = CATEGORY_OPTIONS.find((c) => c.value === val)
  return found ? found.label : val || '通用'
}

function getDifficultyMeta(val: string): { label: string; type: 'success' | 'warning' | 'danger' | 'info' } {
  if (val === 'easy') return { label: '简单', type: 'success' }
  if (val === 'hard') return { label: '困难', type: 'danger' }
  if (val === 'medium') return { label: '中等', type: 'warning' }
  return { label: val || '中等', type: 'info' }
}

function getMasteryMeta(val: string) {
  return MASTERY_OPTIONS.find((m) => m.value === val) ?? MASTERY_OPTIONS[0]
}

async function loadQuestions(keepSelection = true) {
  listLoading.value = true
  try {
    const list = await fetchInterviewQuestions({
      category: filterCategory.value || undefined,
      difficulty: filterDifficulty.value || undefined,
      masteryStatus: filterMastery.value || undefined,
      keyword: filterKeyword.value.trim() || undefined
    })
    questions.value = list
    if (!keepSelection || !list.some((q) => q.id === selectedId.value)) {
      selectedId.value = list.length > 0 ? list[0].id : null
      isEditing.value = false
    }
  } catch (err: any) {
    ElMessage.warning(err?.message || '加载面试宝典失败，请确认后端服务已启动')
  } finally {
    listLoading.value = false
  }
}

onMounted(() => loadQuestions(false))

function selectQuestion(item: InterviewQuestionItem) {
  selectedId.value = item.id
  isEditing.value = false
}

function openAddDialog() {
  newForm.value = { question: '', category: '', difficulty: '' }
  addDialogVisible.value = true
}

async function handleGenerateAndSave() {
  if (newForm.value.question.trim().length < 2) {
    ElMessage.warning('请输入至少 2 个字符的面试题目')
    return
  }
  generating.value = true
  try {
    const created = await generateInterviewQuestion({
      question: newForm.value.question.trim(),
      category: newForm.value.category || undefined,
      difficulty: newForm.value.difficulty || undefined
    })
    ElMessage.success('AI 解析完成，已保存详细解析版与面试背诵版')
    addDialogVisible.value = false
    // 清空筛选以便立即看到新题
    filterCategory.value = ''
    filterDifficulty.value = ''
    filterMastery.value = ''
    filterKeyword.value = ''
    await loadQuestions(false)
    selectedId.value = created.id
    activeAnswerTab.value = 'detailed'
    hideAnswerForQuiz.value = false
    isEditing.value = false
  } catch (err: any) {
    ElMessage.error(err?.message || 'AI 解析面试题失败')
  } finally {
    generating.value = false
  }
}

async function handleMasteryChange(status: MasteryStatus) {
  if (!selectedQuestion.value) return
  try {
    const updated = await updateInterviewQuestion(selectedQuestion.value.id, {
      masteryStatus: status
    })
    replaceInList(updated)
    ElMessage.success(`已标记为「${getMasteryMeta(status).label}」`)
  } catch (err: any) {
    ElMessage.error(err?.message || '更新掌握状态失败')
  }
}

function startEdit() {
  if (!selectedQuestion.value) return
  editForm.value = {
    question: selectedQuestion.value.question,
    category: selectedQuestion.value.category,
    difficulty: selectedQuestion.value.difficulty,
    tags: selectedQuestion.value.tags || '',
    detailedAnalysis: selectedQuestion.value.detailedAnalysis || '',
    reciteAnswer: selectedQuestion.value.reciteAnswer || ''
  }
  isEditing.value = true
}

async function handleSaveEdit() {
  if (!selectedQuestion.value) return
  if (!editForm.value.question.trim()) {
    ElMessage.warning('面试题目不能为空')
    return
  }
  savingEdit.value = true
  try {
    const updated = await updateInterviewQuestion(selectedQuestion.value.id, {
      question: editForm.value.question.trim(),
      category: editForm.value.category,
      difficulty: editForm.value.difficulty,
      tags: editForm.value.tags,
      detailedAnalysis: editForm.value.detailedAnalysis,
      reciteAnswer: editForm.value.reciteAnswer
    })
    replaceInList(updated)
    isEditing.value = false
    ElMessage.success('修改已保存')
  } catch (err: any) {
    ElMessage.error(err?.message || '保存失败')
  } finally {
    savingEdit.value = false
  }
}

async function handleRegenerate() {
  if (!selectedQuestion.value) return
  try {
    await ElMessageBox.confirm(
      '将调用 AI 重新生成该题的「详细解析版」和「面试背诵版」并覆盖当前内容，是否继续？',
      '重新生成确认',
      { type: 'warning', confirmButtonText: '确认重新生成', cancelButtonText: '取消' }
    )
  } catch {
    return
  }

  regenerating.value = true
  try {
    const updated = await regenerateInterviewQuestion(selectedQuestion.value.id)
    replaceInList(updated)
    isEditing.value = false
    ElMessage.success('已重新生成两版答案并保存')
  } catch (err: any) {
    ElMessage.error(err?.message || '重新生成失败')
  } finally {
    regenerating.value = false
  }
}

async function handleDelete() {
  if (!selectedQuestion.value) return
  try {
    await ElMessageBox.confirm(`确认删除面试题「${selectedQuestion.value.question}」？`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }

  try {
    const id = selectedQuestion.value.id
    await deleteInterviewQuestion(id)
    ElMessage.success('已删除该面试题')
    questions.value = questions.value.filter((q) => q.id !== id)
    selectedId.value = questions.value.length > 0 ? questions.value[0].id : null
    isEditing.value = false
  } catch (err: any) {
    ElMessage.error(err?.message || '删除失败')
  }
}

function replaceInList(updated: InterviewQuestionItem) {
  const idx = questions.value.findIndex((q) => q.id === updated.id)
  if (idx >= 0) {
    questions.value[idx] = updated
  }
}
</script>

<template>
  <div class="flex h-full flex-col overflow-hidden bg-slate-50">
    <!-- 顶部概览栏 -->
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-6 py-3">
      <div class="flex items-center gap-4">
        <div>
          <h2 class="text-sm font-bold text-slate-900">个人面试宝典</h2>
          <p class="text-[11px] text-slate-500">
            收录高频面试题，AI 自动生成「详细解析版」+「面试背诵版」双答案
          </p>
        </div>
        <div class="hidden items-center gap-2 text-xs sm:flex">
          <span class="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-700">
            共 {{ stats.total }} 题
          </span>
          <span class="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600">
            待背诵 {{ stats.todo }}
          </span>
          <span class="rounded-full bg-amber-50 px-2.5 py-0.5 text-amber-700">
            复习中 {{ stats.reviewing }}
          </span>
          <span class="rounded-full bg-emerald-50 px-2.5 py-0.5 text-emerald-700">
            已掌握 {{ stats.mastered }}
          </span>
        </div>
      </div>

      <div class="flex items-center gap-2">
        <el-button size="small" :loading="listLoading" @click="loadQuestions(true)">刷新</el-button>
        <el-button type="primary" size="small" @click="openAddDialog">+ 添加面试题（AI 解析）</el-button>
      </div>
    </div>

    <!-- 主体双栏 -->
    <div class="grid flex-1 grid-cols-1 overflow-hidden lg:grid-cols-12">
      <!-- 左侧：筛选与题库列表 -->
      <aside class="flex flex-col overflow-hidden border-r border-slate-200 bg-white lg:col-span-4 xl:col-span-4">
        <div class="space-y-2 border-b border-slate-100 p-3">
          <div class="flex gap-2">
            <el-input
              v-model="filterKeyword"
              size="small"
              clearable
              placeholder="搜索题目或知识点标签..."
              @keyup.enter="loadQuestions(true)"
              @clear="loadQuestions(true)"
            />
            <el-button size="small" @click="loadQuestions(true)">搜索</el-button>
          </div>

          <div class="grid grid-cols-3 gap-2">
            <el-select
              v-model="filterCategory"
              size="small"
              clearable
              placeholder="全部分类"
              @change="loadQuestions(true)"
            >
              <el-option
                v-for="item in CATEGORY_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>

            <el-select
              v-model="filterDifficulty"
              size="small"
              clearable
              placeholder="全部难度"
              @change="loadQuestions(true)"
            >
              <el-option
                v-for="item in DIFFICULTY_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>

            <el-select
              v-model="filterMastery"
              size="small"
              clearable
              placeholder="掌握状态"
              @change="loadQuestions(true)"
            >
              <el-option
                v-for="item in MASTERY_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </div>
        </div>

        <div class="flex-1 overflow-y-auto p-3">
          <div
            v-if="questions.length === 0 && !listLoading"
            class="flex h-48 flex-col items-center justify-center text-center text-xs text-slate-400"
          >
            <p>暂无收录的面试题</p>
            <el-button type="primary" link size="small" class="mt-2" @click="openAddDialog">
              点击添加第一道面试题
            </el-button>
          </div>

          <div class="space-y-2">
            <button
              v-for="item in questions"
              :key="item.id"
              :class="[
                'w-full rounded-xl border p-3 text-left transition',
                selectedId === item.id
                  ? 'border-indigo-500 bg-indigo-50/70 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50'
              ]"
              @click="selectQuestion(item)"
            >
              <div class="flex items-start justify-between gap-2">
                <span class="line-clamp-2 text-xs font-semibold leading-5 text-slate-800">
                  {{ item.question }}
                </span>
                <el-tag :type="getMasteryMeta(item.masteryStatus).type" size="small" class="shrink-0">
                  {{ getMasteryMeta(item.masteryStatus).label }}
                </el-tag>
              </div>

              <div class="mt-2 flex flex-wrap items-center gap-1.5">
                <span class="rounded bg-indigo-50 px-1.5 py-0.5 text-[11px] font-medium text-indigo-700">
                  {{ getCategoryLabel(item.category) }}
                </span>
                <el-tag :type="getDifficultyMeta(item.difficulty).type" size="small" effect="plain">
                  {{ getDifficultyMeta(item.difficulty).label }}
                </el-tag>
                <span
                  v-for="tag in splitTags(item.tags).slice(0, 3)"
                  :key="tag"
                  class="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600"
                >
                  #{{ tag }}
                </span>
              </div>
            </button>
          </div>
        </div>
      </aside>

      <!-- 右侧：题目详情与双版答案 -->
      <main class="flex flex-col overflow-hidden bg-slate-50 lg:col-span-8 xl:col-span-8">
        <div
          v-if="!selectedQuestion"
          class="flex flex-1 flex-col items-center justify-center text-center text-sm text-slate-400"
        >
          <p>请从左侧选择一道面试题，或点击右上角「添加面试题」由 AI 自动生成双版答案</p>
        </div>

        <template v-else>
          <!-- 详情头部 -->
          <div class="border-b border-slate-200 bg-white px-6 py-4">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div class="flex-1">
                <h3 class="text-base font-bold leading-snug text-slate-900">
                  {{ selectedQuestion.question }}
                </h3>
                <div class="mt-2 flex flex-wrap items-center gap-2">
                  <span class="rounded bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                    {{ getCategoryLabel(selectedQuestion.category) }}
                  </span>
                  <el-tag :type="getDifficultyMeta(selectedQuestion.difficulty).type" size="small">
                    {{ getDifficultyMeta(selectedQuestion.difficulty).label }}
                  </el-tag>
                  <span
                    v-for="tag in splitTags(selectedQuestion.tags)"
                    :key="tag"
                    class="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600"
                  >
                    #{{ tag }}
                  </span>
                </div>
              </div>

              <!-- 掌握状态快速切换 -->
              <div class="flex items-center gap-1 rounded-lg bg-slate-100 p-1">
                <button
                  v-for="opt in MASTERY_OPTIONS"
                  :key="opt.value"
                  :class="[
                    'rounded-md px-2.5 py-1 text-xs font-medium transition',
                    selectedQuestion.masteryStatus === opt.value
                      ? 'bg-white text-indigo-600 shadow-sm'
                      : 'text-slate-600 hover:text-slate-900'
                  ]"
                  @click="handleMasteryChange(opt.value)"
                >
                  {{ opt.label }}
                </button>
              </div>
            </div>

            <!-- 答案模式切换与操作栏 -->
            <div class="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
              <div class="flex items-center gap-2">
                <button
                  :class="[
                    'rounded-lg px-3.5 py-1.5 text-xs font-semibold transition',
                    activeAnswerTab === 'detailed'
                      ? 'bg-indigo-600 text-white'
                      : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                  ]"
                  @click="activeAnswerTab = 'detailed'"
                >
                  详细解析版
                </button>
                <button
                  :class="[
                    'rounded-lg px-3.5 py-1.5 text-xs font-semibold transition',
                    activeAnswerTab === 'recite'
                      ? 'bg-emerald-600 text-white'
                      : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                  ]"
                  @click="activeAnswerTab = 'recite'"
                >
                  面试背诵版
                </button>

                <el-switch
                  v-if="!isEditing"
                  v-model="hideAnswerForQuiz"
                  class="ml-3"
                  size="small"
                  active-text="隐藏答案自测"
                />
              </div>

              <div class="flex items-center gap-2">
                <el-button v-if="!isEditing" size="small" @click="startEdit">编辑</el-button>
                <el-button
                  v-if="!isEditing"
                  size="small"
                  :loading="regenerating"
                  @click="handleRegenerate"
                >
                  重新 AI 生成
                </el-button>
                <el-button v-if="!isEditing" type="danger" plain size="small" @click="handleDelete">
                  删除
                </el-button>

                <template v-if="isEditing">
                  <el-button size="small" @click="isEditing = false">取消</el-button>
                  <el-button type="primary" size="small" :loading="savingEdit" @click="handleSaveEdit">
                    保存修改
                  </el-button>
                </template>
              </div>
            </div>
          </div>

          <!-- 内容区：阅读 / 自测 / 编辑 -->
          <div class="flex-1 overflow-y-auto p-6">
            <!-- 编辑模式 -->
            <div v-if="isEditing" class="mx-auto max-w-4xl space-y-4 rounded-xl border border-slate-200 bg-white p-5">
              <div>
                <label class="mb-1 block text-xs font-semibold text-slate-700">面试题目</label>
                <el-input v-model="editForm.question" type="textarea" :rows="2" />
              </div>

              <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label class="mb-1 block text-xs font-semibold text-slate-700">技术分类</label>
                  <el-select v-model="editForm.category" class="w-full" size="small">
                    <el-option
                      v-for="item in CATEGORY_OPTIONS"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </div>
                <div>
                  <label class="mb-1 block text-xs font-semibold text-slate-700">难度</label>
                  <el-select v-model="editForm.difficulty" class="w-full" size="small">
                    <el-option
                      v-for="item in DIFFICULTY_OPTIONS"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </div>
                <div>
                  <label class="mb-1 block text-xs font-semibold text-slate-700">标签（英文逗号分隔）</label>
                  <el-input v-model="editForm.tags" size="small" placeholder="例如: JVM,GC,内存模型" />
                </div>
              </div>

              <div>
                <label class="mb-1 block text-xs font-semibold text-indigo-700">详细解析版（Markdown）</label>
                <el-input
                  v-model="editForm.detailedAnalysis"
                  type="textarea"
                  :rows="10"
                  class="font-mono text-xs"
                />
              </div>

              <div>
                <label class="mb-1 block text-xs font-semibold text-emerald-700">面试背诵版（Markdown）</label>
                <el-input
                  v-model="editForm.reciteAnswer"
                  type="textarea"
                  :rows="8"
                  class="font-mono text-xs"
                />
              </div>
            </div>

            <!-- 隐藏答案自测遮罩 -->
            <div
              v-else-if="hideAnswerForQuiz"
              class="mx-auto flex h-72 max-w-3xl flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center"
            >
              <div class="text-sm font-semibold text-slate-800">自测模式已开启</div>
              <p class="mt-2 max-w-md text-xs leading-relaxed text-slate-500">
                请先在脑海中组织这道题的核心原理、关键点与实战案例，再点击下方按钮核对「{{
                  activeAnswerTab === 'detailed' ? '详细解析版' : '面试背诵版'
                }}」。
              </p>
              <el-button type="primary" size="small" class="mt-5" @click="hideAnswerForQuiz = false">
                揭晓答案
              </el-button>
            </div>

            <!-- Markdown 答案展示 -->
            <div
              v-else
              class="mx-auto max-w-4xl rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
            >
              <div
                v-if="activeAnswerTab === 'recite'"
                class="mb-4 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3.5 py-2 text-xs text-emerald-800"
              >
                提示：此版本面向面试现场口述（约 1~2 分钟），建议按总-分-总结构背诵。
              </div>
              <div
                class="interview-markdown"
                v-html="activeAnswerTab === 'detailed' ? renderedDetailedHtml : renderedReciteHtml"
              />
            </div>
          </div>
        </template>
      </main>
    </div>

    <!-- 新增面试题弹窗 -->
    <el-dialog
      v-model="addDialogVisible"
      title="添加面试题（AI 自动生成详细解析 + 面试背诵版）"
      width="560px"
      :close-on-click-modal="!generating"
    >
      <div class="space-y-4">
        <div>
          <label class="mb-1.5 block text-xs font-semibold text-slate-700">面试题目 / 关键词 *</label>
          <el-input
            v-model="newForm.question"
            type="textarea"
            :rows="3"
            placeholder="支持输入简短关键词或口语化问题（如：mysql 索引失效场景），AI 会自动润色为官方标准面试题"
          />
        </div>

        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="mb-1.5 block text-xs font-semibold text-slate-700">
              技术分类（可选，留空由 AI 识别）
            </label>
            <el-select v-model="newForm.category" class="w-full" clearable placeholder="由 AI 自动识别">
              <el-option
                v-for="item in CATEGORY_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </div>
          <div>
            <label class="mb-1.5 block text-xs font-semibold text-slate-700">
              题目难度（可选，留空由 AI 评估）
            </label>
            <el-select v-model="newForm.difficulty" class="w-full" clearable placeholder="由 AI 自动评估">
              <el-option
                v-for="item in DIFFICULTY_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </div>
        </div>

        <p class="rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-500">
          提交后系统会优先检索本地 Milvus 知识库，自动将输入润色为<strong>官方标准面试题</strong>，并同时生成「详细解析版」（含原理、代码示例、易错点与高频追问）和「面试背诵版」（口语化精炼背诵稿）保存至 MySQL。
        </p>
      </div>

      <template #footer>
        <el-button :disabled="generating" @click="addDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="generating" @click="handleGenerateAndSave">
          {{ generating ? 'AI 解析生成中...' : 'AI 解析并收录' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.interview-markdown {
  font-size: 0.875rem;
  line-height: 1.75;
  color: #1e293b;
}

.interview-markdown :deep(h1),
.interview-markdown :deep(h2),
.interview-markdown :deep(h3),
.interview-markdown :deep(h4) {
  margin-top: 1.25rem;
  margin-bottom: 0.5rem;
  font-weight: 700;
  color: #0f172a;
}

.interview-markdown :deep(h2) {
  font-size: 1.05rem;
  border-bottom: 1px solid #e2e8f0;
  padding-bottom: 0.25rem;
}

.interview-markdown :deep(h3) {
  font-size: 0.95rem;
}

.interview-markdown :deep(p) {
  margin-bottom: 0.75rem;
}

.interview-markdown :deep(ul),
.interview-markdown :deep(ol) {
  margin-bottom: 0.75rem;
  padding-left: 1.4rem;
}

.interview-markdown :deep(ul) {
  list-style-type: disc;
}

.interview-markdown :deep(ol) {
  list-style-type: decimal;
}

.interview-markdown :deep(li) {
  margin-bottom: 0.3rem;
}

.interview-markdown :deep(pre) {
  margin: 0.75rem 0;
  overflow-x: auto;
  border-radius: 0.5rem;
  background-color: #0f172a;
  padding: 0.85rem 1rem;
  color: #e2e8f0;
  font-size: 0.8rem;
}

.interview-markdown :deep(code) {
  border-radius: 0.25rem;
  background-color: #f1f5f9;
  padding: 0.1rem 0.35rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.82em;
  color: #4f46e5;
}

.interview-markdown :deep(pre code) {
  background-color: transparent;
  padding: 0;
  color: inherit;
}

.interview-markdown :deep(blockquote) {
  margin: 0.75rem 0;
  border-left: 3px solid #6366f1;
  background-color: #f8fafc;
  padding: 0.5rem 0.85rem;
  color: #475569;
}

.interview-markdown :deep(strong) {
  font-weight: 600;
  color: #0f172a;
}
</style>
