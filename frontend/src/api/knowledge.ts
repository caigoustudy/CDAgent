import type { KnowledgeBaseItem, KnowledgeDocItem } from '@/types/agent'
import { authFetch } from '@/utils/auth'

export async function fetchKnowledgeBases(): Promise<KnowledgeBaseItem[]> {
  const res = await authFetch('/api/v1/knowledge/bases')
  const json = await res.json()
  return json.data ?? []
}

export async function createKnowledgeBase(payload: {
  name: string
  domain: string
  description: string
}): Promise<KnowledgeBaseItem> {
  const res = await authFetch('/api/v1/knowledge/bases', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  const json = await res.json()
  return json.data
}

export async function fetchDocuments(kbId?: number): Promise<KnowledgeDocItem[]> {
  const query = kbId ? `?kbId=${kbId}` : ''
  const res = await authFetch(`/api/v1/knowledge/documents${query}`)
  const json = await res.json()
  return json.data ?? []
}

export async function uploadDocument(payload: {
  kbId: number
  title: string
  docType: string
  content: string
}): Promise<KnowledgeDocItem> {
  const res = await authFetch('/api/v1/knowledge/documents', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  const json = await res.json()
  return json.data
}

export async function deleteDocumentApi(docId: number): Promise<void> {
  await authFetch(`/api/v1/knowledge/documents/${docId}`, { method: 'DELETE' })
}
