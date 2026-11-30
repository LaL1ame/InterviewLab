import type {
  DashboardStats,
  DataStats,
  Health,
  Interview,
  InterviewCreatePayload,
  InterviewList,
  Report,
  Resume,
  Settings,
  SettingsUpdate,
  StreamHandlers,
  TestLlmResult,
} from '@/types'

const API_BASE = '/api'

export class ApiError extends Error {
  code: string
  status: number

  constructor(message: string, code = 'UNKNOWN', status = 0) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

async function toApiError(response: Response): Promise<ApiError> {
  let message = `请求失败 (HTTP ${response.status})`
  let code = 'HTTP_ERROR'
  try {
    const body = await response.json()
    const error = body?.error
    if (error && typeof error.message === 'string') {
      message = error.message
      code = error.code ?? code
    } else if (typeof body?.detail === 'string') {
      message = body.detail
    } else if (body?.detail && typeof body.detail.message === 'string') {
      message = body.detail.message
      code = body.detail.code ?? code
    }
  } catch {
    // keep the default message
  }
  return new ApiError(message, code, response.status)
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers })
  } catch (error) {
    throw new ApiError(
      `无法连接后端服务,请确认 backend 已启动。(${error instanceof Error ? error.message : error})`,
      'NETWORK_ERROR',
    )
  }
  if (!response.ok) throw await toApiError(response)
  if (response.status === 204) return undefined as T
  const text = await response.text()
  return (text ? JSON.parse(text) : undefined) as T
}

function dispatchEvent(block: string, handlers: StreamHandlers): void {
  let name = 'message'
  const dataLines: string[] = []
  for (const rawLine of block.split(/\r?\n/)) {
    const line = rawLine.trimEnd()
    if (line.startsWith('event:')) name = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
  }
  if (!dataLines.length) return
  let data: Record<string, unknown>
  try {
    data = JSON.parse(dataLines.join('\n'))
  } catch {
    return
  }
  switch (name) {
    case 'status':
      handlers.onStatus?.(data as never)
      break
    case 'delta':
      handlers.onDelta?.(data as never)
      break
    case 'question':
      handlers.onQuestion?.(data as never)
      break
    case 'progress':
      handlers.onProgress?.(data as never)
      break
    case 'completed':
      handlers.onCompleted?.(data as never)
      break
    case 'error':
      handlers.onError?.(data as never)
      break
    case 'done':
      handlers.onDone?.()
      break
    default:
      break
  }
}

async function postStream(
  path: string,
  body: unknown,
  handlers: StreamHandlers,
): Promise<void> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch (error) {
    throw new ApiError(
      `无法连接后端服务。(${error instanceof Error ? error.message : error})`,
      'NETWORK_ERROR',
    )
  }
  if (!response.ok) throw await toApiError(response)
  if (!response.body) throw new ApiError('当前浏览器不支持流式响应。', 'STREAM_UNSUPPORTED')

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  const separator = /\r?\n\r?\n/
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      let match: RegExpExecArray | null
      while ((match = separator.exec(buffer))) {
        const block = buffer.slice(0, match.index)
        buffer = buffer.slice(match.index + match[0].length)
        if (block.trim()) dispatchEvent(block, handlers)
      }
    }
    if (buffer.trim()) dispatchEvent(buffer, handlers)
  } finally {
    reader.releaseLock()
  }
}

export const api = {
  health: () => request<Health>('/health'),

  getSettings: () => request<Settings>('/settings'),
  saveSettings: (payload: SettingsUpdate) =>
    request<Settings>('/settings', { method: 'PUT', body: JSON.stringify(payload) }),
  testLlm: (payload: { base_url?: string; api_key?: string; model?: string }) =>
    request<TestLlmResult>('/settings/test-llm', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listResumes: () => request<Resume[]>('/resumes'),
  getResume: (id: number) => request<Resume>(`/resumes/${id}`),
  uploadResume: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Resume>('/resumes/upload', { method: 'POST', body: form })
  },
  deleteResume: (id: number) =>
    request<{ ok: boolean }>(`/resumes/${id}`, { method: 'DELETE' }),

  createInterview: (payload: InterviewCreatePayload) =>
    request<Interview>('/interviews', { method: 'POST', body: JSON.stringify(payload) }),
  listInterviews: (params: {
    job?: string
    status?: string
    date_from?: string
    date_to?: string
    limit?: number
    offset?: number
  }) => {
    const query = new URLSearchParams()
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') query.set(key, String(value))
    })
    return request<InterviewList>(`/interviews?${query.toString()}`)
  },
  getInterview: (id: number) => request<Interview>(`/interviews/${id}`),
  deleteInterview: (id: number) =>
    request<{ ok: boolean }>(`/interviews/${id}`, { method: 'DELETE' }),
  startInterview: (id: number, handlers: StreamHandlers) =>
    postStream(`/interviews/${id}/start`, undefined, handlers),
  answer: (id: number, text: string, handlers: StreamHandlers) =>
    postStream(`/interviews/${id}/answer`, { text }, handlers),
  pauseInterview: (id: number) =>
    request<{ ok: boolean; status: string }>(`/interviews/${id}/pause`, { method: 'POST' }),
  resumeInterview: (id: number) =>
    request<{ ok: boolean; status: string; interview?: Interview }>(
      `/interviews/${id}/resume`,
      { method: 'POST' },
    ),
  skipQuestion: (id: number) =>
    request<{ completed: boolean; question?: unknown; interview: Interview }>(
      `/interviews/${id}/next`,
      { method: 'POST' },
    ),
  finishInterview: (id: number) =>
    request<Report>(`/interviews/${id}/finish`, { method: 'POST' }),
  getReport: (id: number) => request<Report>(`/interviews/${id}/report`),
  generateReport: (id: number) =>
    request<Report>(`/interviews/${id}/report`, { method: 'POST' }),

  dashboard: () => request<DashboardStats>('/dashboard'),

  dataStats: () => request<DataStats>('/data/stats'),
  clearInterviews: () =>
    request<{ ok: boolean; deleted: number }>('/data/interviews', { method: 'DELETE' }),
  clearResumes: () =>
    request<{ ok: boolean; deleted: number; files_removed: number }>('/data/resumes', {
      method: 'DELETE',
    }),
}
