import type { InterviewQuestionItem } from '@/types/agent'
import { authFetch } from '@/utils/auth'

interface ApiEnvelope<T> {
  code: number
  message: string
  data: T
}

async function parseResponse<T>(res: Response): Promise<T> {
  const json = (await res.json()) as ApiEnvelope<T>
  if (!res.ok || json.code !== 0) {
    throw new Error(json.message || `请求失败 (${res.status})`)
  }
  return json.data
}

export async function fetchInterviewQuestions(params?: {
  category?: string
  difficulty?: string
  masteryStatus?: string
  keyword?: string
}): Promise<InterviewQuestionItem[]> {
  const search = new URLSearchParams()
  if (params?.category) search.set('category', params.category)
  if (params?.difficulty) search.set('difficulty', params.difficulty)
  if (params?.masteryStatus) search.set('masteryStatus', params.masteryStatus)
  if (params?.keyword) search.set('keyword', params.keyword)
  const qs = search.toString()
  const res = await authFetch(`/api/v1/interview/questions${qs ? `?${qs}` : ''}`)
  return (await parseResponse<InterviewQuestionItem[]>(res)) ?? []
}

export async function generateInterviewQuestion(payload: {
  question: string
  category?: string
  difficulty?: string
}): Promise<InterviewQuestionItem> {
  const res = await authFetch('/api/v1/interview/questions/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  return parseResponse<InterviewQuestionItem>(res)
}

export async function regenerateInterviewQuestion(id: number): Promise<InterviewQuestionItem> {
  const res = await authFetch(`/api/v1/interview/questions/${id}/regenerate`, {
    method: 'POST'
  })
  return parseResponse<InterviewQuestionItem>(res)
}

export async function updateInterviewQuestion(
  id: number,
  payload: Partial<{
    question: string
    category: string
    difficulty: string
    tags: string
    detailedAnalysis: string
    reciteAnswer: string
    masteryStatus: string
  }>
): Promise<InterviewQuestionItem> {
  const res = await authFetch(`/api/v1/interview/questions/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  return parseResponse<InterviewQuestionItem>(res)
}

export async function deleteInterviewQuestion(id: number): Promise<void> {
  const res = await authFetch(`/api/v1/interview/questions/${id}`, {
    method: 'DELETE'
  })
  await parseResponse<boolean>(res)
}
