const BASE = '/api'

async function request<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(body.detail ?? `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  // Pipeline
  getPipelineStatus: () => request<import('../types').ProcessStatus[]>('/pipeline/status'),
  startComponent: (name: string) => request<import('../types').ActionResult>(`/pipeline/${name}/start`, { method: 'POST' }),
  stopComponent: (name: string) => request<import('../types').ActionResult>(`/pipeline/${name}/stop`, { method: 'POST' }),
  getComponentLogs: (name: string, lines = 100) => request<{ lines: string[] }>(`/pipeline/${name}/logs?lines=${lines}`),

  // Settings
  getSettings: () => request<import('../types').SettingsResponse>('/settings'),
  putSettings: (values: Record<string, string>) => request<{ ok: boolean }>('/settings', { method: 'PUT', body: JSON.stringify({ values }) }),

  // Levels
  getLevels: () => request<{ entries: import('../types').LevelEntry[] }>('/levels'),
  addLevel: (entry: import('../types').LevelEntry) => request<import('../types').LevelEntry>('/levels', { method: 'POST', body: JSON.stringify(entry) }),
  updateLevel: (ticker: string, entry: import('../types').LevelEntry) => request<import('../types').LevelEntry>(`/levels/${ticker}`, { method: 'PUT', body: JSON.stringify(entry) }),
  deleteLevel: (ticker: string) => request<{ ok: boolean }>(`/levels/${ticker}`, { method: 'DELETE' }),
  runPipeline: () => request<{ ok: boolean; steps: unknown[] }>('/levels/run-pipeline', { method: 'POST' }),

  // Dashboard
  getDashboard: () => request<import('../types').DashboardSnapshot>('/status'),
}
