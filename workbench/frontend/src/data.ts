import type { AuditCard, Bundle, Catalog, Config, DemoCase, Health, Mode, Preset } from './types'

async function json<T>(url: string, signal: AbortSignal, init?: RequestInit): Promise<T> {
  const response = await fetch(url, { ...init, signal })
  if (!response.ok) throw new Error(`Request failed (HTTP ${response.status})`)
  return response.json()
}

export async function loadStatic(signal: AbortSignal): Promise<Catalog> {
  const data = await json<Bundle>(`${import.meta.env.BASE_URL}demo-bundle.json`, signal)
  if (data.schema_version !== 1 || !data.cases?.length || !data.cards) throw new Error('Incompatible demo bundle')
  return { ...data, source: 'static' }
}

export async function loadCatalog(signal: AbortSignal): Promise<Catalog> {
  try {
    const probe = AbortSignal.any([signal, AbortSignal.timeout(3000)])
    const health = await json<Health>('/api/health', probe)
    if (!health.capabilities?.includes('BEV027')) throw new Error('Workbench API unavailable')
    const [index, mcp] = await Promise.all([
      json<{ id: string }[]>('/api/cases', probe), json<Config>('/api/mcp/config', probe),
    ])
    const cases = await Promise.all(index.map(c => json<DemoCase>(`/api/cases/${encodeURIComponent(c.id)}`, probe)))
    if (!cases.length) throw new Error('Empty case library')
    return { source: 'live', health, cases, mcp }
  } catch (error) {
    if (signal.aborted) throw error
    return loadStatic(signal)
  }
}

export function cardKey(c: DemoCase, p: Preset, mode: Mode, semantic: boolean) {
  return [c.id, p.id, mode, String(semantic)].join('/')
}

export function replay(catalog: Catalog, key: string): AuditCard {
  const card = catalog.cards?.[key]
  if (!card) throw new Error('This audit is missing from the demo bundle.')
  return card
}

export async function liveAudit(c: DemoCase, p: Preset, mode: Mode, semantic: boolean, signal: AbortSignal) {
  const { block_id, claim, quote, first_sentence, last_sentence } = p
  return json<AuditCard>('/api/audit/evaluate', AbortSignal.any([signal, AbortSignal.timeout(15000)]), {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ document: c.document, profile: c.profile, claim, quote, block_id,
      first_sentence, last_sentence, admission_mode: mode, enable_semantic_support: semantic }),
  })
}

export function downloadCard(card: AuditCard) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(card, null, 2) + '\n'], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `audit-${card.audit_id}.json`
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
