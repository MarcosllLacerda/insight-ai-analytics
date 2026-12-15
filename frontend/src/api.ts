export type Value = string | number | boolean | null | object
export type Result = {
  columns: string[]; rows: Value[][]; masked_columns?: string[]; total?: number; has_more?: boolean; offset?: number
  returned_rows?: number; duration_ms?: number; id?: string; sql?: string
  evidence?: { cache_hit?: boolean; datasets: { id: string; table: string; version: number; hash: string }[] }
}
export type Column = { name: string; type: string; role: string; potentially_sensitive?: boolean }
export type Dataset = {
  id: string; name: string; table_name: string; synthetic: boolean; source: string; schema: Column[]
  rows: number; bytes: number; version: number; hash: string; description: string; tags: string[]
  created_at: string; lineage?: { source_id: string; source_version: number; operations: unknown[] }
}
export type Preferences = {
  number_format?: string; date_format?: string; chart_color?: string; ai_cache?: boolean; mask_previews?: boolean
  restricted_columns?: string[]
}
export type Workspace = { id: string; name: string; description: string; preferences: Preferences }
export type Overview = {
  metric: string | null; date_field: string | null; total: number
  series: { period: string; value: number; records: number }[]
}
export type Profile = {
  profile: { rows: number; columns: ProfileColumn[]; missing: number; duplicates: number
    completeness: number; unique_rows: number; distribution: Record<string, number> }
  overview: Overview
}
export type ProfileColumn = Column & {
  kind: string; missing: number; unique: number; completeness: number; key_candidate: boolean
  stats?: Record<string, Value>; histogram?: { bin: string; count: number }[]
}
export type History = { id: string; sql: string; origin: string; duration_ms: number; status: string; created_at: string; returned_rows: number }
export type Artifact<T = Record<string, unknown>> = { id: string; title: string; created_at: string; data: T; source_status?: 'stale' | 'current' | 'untracked' }
export type AIStatus = {
  configured: boolean; model: string; tokens_today: number; daily_limit: number; requests_today: number; daily_request_limit?: number
  cache_hits: number; errors_today: number; last_latency_ms?: number
}
export type AIAnswer = { question: string; dataset: string; result?: Result; clarification_required: boolean; tokens?: number; mode?: string }
export type ImportResult = { filename: string; accepted: number; rejected: number | null; transformed?: number; error?: string
  schema?: Record<string, string>; sample?: Record<string, Value>[]; dataset?: Dataset }

export type ImportJob = {
  run_id: string; stage: string; total: number; completed: number; filename: string
  preview: boolean; cancel_requested: boolean; updated_at: string; results?: ImportResult[]
}
export type Original = {id: string; filename: string; hash: string; bytes: number}
export const importFinished = (stage: string) => ['completed', 'cancelled', 'failed'].includes(stage)

export async function api<T>(path: string, method = 'GET', body?: unknown, signal?: AbortSignal): Promise<T> {
  const form = body instanceof FormData
  const response = await fetch('/api' + path, {
    method, signal,
    headers: body && !form ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? form ? body : JSON.stringify(body) : undefined,
  })
  const data = await response.json()
  if (!response.ok) {
    const detail = typeof data.detail === 'string' ? data.detail : 'Revise os campos informados.'
    throw new Error(detail)
  }
  return data as T
}

export const number = (value: number | undefined, digits = 0, locale = 'pt-BR') =>
  value == null ? '—' : new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(value)
export const money = (value: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 }).format(value)
export const shortDate = (value: string) => new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short' }).format(new Date(value))
export const quote = (name: string) => '"' + name.replaceAll('"', '""') + '"'
export const tableSQL = (dataset?: Dataset) => dataset ? `SELECT *\nFROM ${quote(dataset.table_name)}` : 'SELECT 1 AS valor'
export function download(name: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], {type}))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export function csv(result: Result, name = 'resultado.csv') {
  const encode = (value: Value) => {
    let cell = value == null ? '' : typeof value === 'object' ? JSON.stringify(value) : String(value)
    if (typeof value === 'string' && /^[=+@\-\t\r\n]/.test(cell)) cell = "'" + cell
    return '"' + cell.replaceAll('"', '""') + '"'
  }
  download(name, [result.columns, ...result.rows].map(row => row.map(encode).join(',')).join('\r\n'), 'text/csv;charset=utf-8')
}
