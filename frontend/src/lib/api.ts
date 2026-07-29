export type Category = 'it' | 'other'
export type Source = 'hh' | 'habr' | 'trudvsem' | 'superjob' | 'geekjob' | 'rabota'
export type WorkFormat = 'office' | 'remote' | 'hybrid' | 'unknown'

export interface Vacancy {
  id: string
  source: Source
  category: Category
  title: string
  company: string | null
  url: string
  city: string | null
  work_format: WorkFormat
  salary: string | null
  experience: string | null
  published_at: string | null
  query: string | null
}

export interface VacancyListResponse {
  items: Vacancy[]
  total: number
  page: number
  page_size: number
  pages: number
  cached_at: string | null
  sources: Record<string, string>
}

export interface RefreshResponse {
  ok: boolean
  total: number
  by_source: Record<string, number>
  errors: Record<string, string>
}

export async function fetchVacancies(params: {
  category?: string
  source?: string
  q?: string
  page?: number
  page_size?: number
}): Promise<VacancyListResponse> {
  const qs = new URLSearchParams()
  if (params.category) qs.set('category', params.category)
  if (params.source) qs.set('source', params.source)
  if (params.q) qs.set('q', params.q)
  if (params.page) qs.set('page', String(params.page))
  if (params.page_size) qs.set('page_size', String(params.page_size))
  const r = await fetch(`/api/vacancies?${qs}`)
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return r.json()
}

export async function refreshVacancies(): Promise<RefreshResponse> {
  const r = await fetch('/api/refresh', { method: 'POST' })
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return r.json()
}
