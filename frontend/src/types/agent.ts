export interface ConversationItem {
  id: number
  title: string
  createdAt?: string
  updatedAt?: string
}

export interface TraceEvent {
  event: string
  data: Record<string, any>
  timestamp: number
}

export interface ChatMessageItem {
  id?: number
  role: 'user' | 'assistant'
  content: string
  attachmentType?: 'none' | 'stacktrace' | 'config' | 'sql'
  attachmentText?: string
  traces?: TraceEvent[]
}

export interface KnowledgeBaseItem {
  id: number
  name: string
  domain: 'java' | 'python' | 'middleware' | 'general'
  description: string
}

export interface KnowledgeDocItem {
  id: number
  kbId: number
  title: string
  docType: string
  status: 'PENDING' | 'INDEXING' | 'READY' | 'FAILED'
  chunkCount: number
  errorMsg?: string | null
  createdAt?: string
}

export type MasteryStatus = 'TODO' | 'REVIEWING' | 'MASTERED'

export interface InterviewQuestionItem {
  id: number
  question: string
  category: string
  difficulty: 'easy' | 'medium' | 'hard' | string
  tags: string
  detailedAnalysis: string
  reciteAnswer: string
  masteryStatus: MasteryStatus | string
  createdAt?: string
  updatedAt?: string
}
