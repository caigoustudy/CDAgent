const TOKEN_STORAGE_KEY = 'cdagent_access_token'

type UnauthorizedHandler = () => void
let unauthorizedHandler: UnauthorizedHandler | null = null

export function setUnauthorizedHandler(handler: UnauthorizedHandler) {
  unauthorizedHandler = handler
}

export function getAuthToken(): string {
  return localStorage.getItem(TOKEN_STORAGE_KEY) || ''
}

export function setAuthToken(token: string) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
  }
}

export function clearAuthToken() {
  localStorage.removeItem(TOKEN_STORAGE_KEY)
}

export async function authFetch(input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers || {})
  const token = getAuthToken()
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(input, {
    ...init,
    headers
  })

  if (response.status === 401) {
    clearAuthToken()
    unauthorizedHandler?.()
  }

  return response
}

export async function fetchAuthStatus(): Promise<{
  authEnabled: boolean
  authenticated: boolean
}> {
  const res = await authFetch('/api/v1/auth/status')
  const json = await res.json()
  return json.data ?? { authEnabled: false, authenticated: true }
}

export async function loginWithPassword(password: string): Promise<{
  authEnabled: boolean
  token: string
  expiresInSeconds: number
}> {
  const res = await fetch('/api/v1/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ password })
  })
  const json = await res.json()
  if (!res.ok || json.code !== 0) {
    throw new Error(json.message || '登录失败')
  }
  const data = json.data
  if (data?.token) {
    setAuthToken(data.token)
  }
  return data
}
