export const modeLabels = {
  hybrid_hazard_first: 'Hybrid hazard first',
  pure_hazard: 'Pure hazard',
  human_review: 'Human review',
  prefer_sentence_positions: 'Prefer sentence positions',
} as const
export type Mode = keyof typeof modeLabels
export interface Block {
  id: string; kind: string; label: string; text: string; bbox: [number, number, number, number]; start: number
}
export interface Page { number: number; width: number; height: number; blocks: Block[] }
export interface Source {
  id: string; title: string; collection: string; authors: string; edition: string; pages: Page[]
}
export interface Claim { subject: string; predicate: string; object: string; scope: string[] }
export interface Preset {
  id: string; label: string; claim: Claim; quote: string; block_id: string
  first_sentence?: number | null; last_sentence?: number | null
}
export interface DemoCase {
  id: string; title: string; category: string; accent: 'green' | 'rose' | 'amber'
  profile: string; document: Source; presets: Preset[]
}
export interface AuditCard {
  audit_id: string; claim: Claim; quote: string; profile: string; markdown: string
  hazards: string[]; review_queue: string; validator_status: string
  provenance: {
    citation: string; source_sha256: string; block_id: string; exact: boolean; page: number
    bbox: number[]; block_span: [number, number] | null; page_span: [number, number] | null
  }
  admission: { mode: Mode; admitted: boolean; route: string | null; reason: string; blocking: string[]; human_review: string; ocr_status: string }
  diagnostics: { rule_id: string; severity: string; message: string; field_path: string }[]
  semantic: { label: string; reason: string; explanation: string; quote_verified: boolean }
  checklist: { label: string; passed: boolean; detail: string }[]
}
export interface Health { status: string; versions: { evidport: string; bioevidence_validator: string }; capabilities: string[] }
export type Config = Record<'claude_desktop' | 'codex_cli' | 'cursor', string>
export interface Bundle { schema_version: number; cases: DemoCase[]; cards: Record<string, AuditCard>; mcp: Config; health: Health }
export interface Catalog { source: 'live' | 'static'; cases: DemoCase[]; health: Health; mcp: Config; cards?: Bundle['cards'] }
