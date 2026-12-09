const TOKEN_KEY = 'smart_attendance_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number
  detail: unknown
  constructor(status: number, message: string, detail?: unknown) {
    super(message)
    this.status = status
    this.detail = detail
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit & { rawBlob?: boolean } = {}
): Promise<T> {
  const token = getToken()
  const headers = new Headers(options.headers || {})
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (!(options.body instanceof FormData) && options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const res = await fetch(`/api/v1${path}`, { ...options, headers })
  if (!res.ok) {
    let msg = `请求失败 (${res.status})`
    let detail: unknown = null
    try {
      const data = await res.json()
      detail = data.detail
      if (typeof data.detail === 'string') msg = data.detail
      else if (data.detail && typeof data.detail === 'object' && 'message' in data.detail) {
        msg = String((data.detail as any).message)
      }
    } catch {
      // ignore json parse error
    }
    if (res.status === 401 && path !== '/auth/login') {
      setToken(null)
    }
    throw new ApiError(res.status, msg, detail)
  }

  if (options.rawBlob) {
    return (await res.blob()) as unknown as T
  }
  return (await res.json()) as T
}

export async function downloadFile(path: string, fallbackName: string) {
  const blob = await apiRequest<Blob>(path, { rawBlob: true })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = fallbackName
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
