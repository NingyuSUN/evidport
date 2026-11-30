import { useState } from 'react'
import { ArrowDownToLine, Check, CircleCheck, CircleDashed, ClipboardCheck, Copy, FileCheck2, ListChecks, Pencil, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react'
import ClaimEditor from './ClaimEditor'
import { downloadCard } from './data'
import type { AuditCard, DemoCase, Preset } from './types'

interface Props {
  sample: DemoCase; preset: Preset; card: AuditCard | null; semantic: boolean; onSemantic: () => void
  onEdit?: (p: Preset) => void
  onPreset: (id: string) => void; notify: (s: string) => void; busy: boolean
}

const verdicts: Record<string, string> = { supported: 'Supported', contradicted: 'Contradicted', unassessable: 'Uncertain',
  unsupported: 'Unsupported', partially_supported: 'Partially supported', disabled: 'Disabled' }

export default function AuditInspector({ sample, preset, card, semantic, onSemantic, onPreset, onEdit, notify, busy }: Props) {
  const [tab, setTab] = useState<'audit' | 'checklist'>('audit')
  const [editing, setEditing] = useState(false)
  const label = card?.semantic.label || ''
  const color = label === 'supported' ? 'green' : ['contradicted', 'unsupported'].includes(label) ? 'rose' : label === 'disabled' ? 'neutral' : 'amber'
  const Icon = color === 'green' ? ShieldCheck : color === 'rose' ? XCircle : ShieldAlert
  const claim = preset.claim
  async function copy() {
    if (!card) return
    try { await navigator.clipboard.writeText(card.markdown); notify('Markdown audit card copied.') }
    catch { notify('Clipboard unavailable. Download the JSON card to access its Markdown.') }
  }
  return <section className="panel audit-panel" aria-labelledby="audit-heading">
    <div className="panel-head"><h2 id="audit-heading"><ClipboardCheck />Audit inspector</h2>
      {card && <span className={`tag queue ${card.review_queue === 'clear' ? 'green' : 'amber'}`}><i className="dot" />
        {card.review_queue === 'clear' ? 'Queue clear' : card.review_queue === 'rejected' ? 'Rejected' : 'Needs review'}</span>}
    </div>
    <div className="audit-tabs">
      <button aria-pressed={tab === 'audit'} onClick={() => setTab('audit')}><FileCheck2 size={15} />Audit card</button>
      <button aria-pressed={tab === 'checklist'} onClick={() => setTab('checklist')}><ListChecks size={16} />Evidence checklist</button>
    </div>
    <div className="audit-content">
      <div className="section-label"><label htmlFor="preset">Claim preset</label>{onEdit && <button className="edit-link" onClick={() => setEditing(v => !v)} aria-expanded={editing}><Pencil size={12} />Edit</button>}</div>
      <select id="preset" className="preset-select" value={preset.id} onChange={e => { setEditing(false); onPreset(e.target.value) }}>
        {preset.id.startsWith('custom-') && <option value={preset.id}>{preset.label}</option>}
        {sample.presets.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}</select>
      {editing && onEdit && <ClaimEditor key={preset.id} preset={preset} cancel={() => setEditing(false)}
        apply={p => { setEditing(false); onEdit(p) }} />}
      <div className="claim-text">{claim.subject} {claim.predicate.replaceAll('_', ' ')} {claim.object.replace(/\.$/, '')}.</div>
      {tab === 'audit' ? <>
        <div className="rule-line"><span className="section-label">Semantic support <code>BEV027</code></span>
          <button role="switch" aria-label="Enable semantic support" aria-checked={semantic} className={'switch ' + (semantic ? 'on' : '')}
            onClick={onSemantic}><span /></button></div>
        <div className={'verdict ' + color} aria-live="polite">
          <div className="verdict-title"><Icon size={21} /><strong>{busy ? 'Evaluating…' : verdicts[label] || 'Awaiting audit'}</strong></div>
          <p>{card?.semantic.explanation || 'Checking the selected evidence.'}</p>
        </div>
        <div className="rule-line"><span className="section-label">Rule diagnostics</span><span className="count">{card?.diagnostics.length ?? '–'}</span></div>
        <div className="diagnostics"><table><thead><tr><th>Rule</th><th>Finding</th></tr></thead>
          <tbody>{card?.diagnostics.map((f, index) => <tr key={index}><td><code className={f.severity === 'error' ? 'rose' : 'amber'}>{f.rule_id}</code>
            <small>{f.severity}</small></td><td>{f.message}</td></tr>)}</tbody></table>
          {card && !card.diagnostics.length && <p className="clear-row"><CircleCheck size={16} />No rule findings</p>}</div>
        <div className="detail-lines">
          <div><span>Admission route</span><code>{card ? (card.admission.route || card.admission.reason).replaceAll('_', ' ') : '…'}</code></div>
          <div><span>Validation profile</span><code>{sample.profile}</code></div>
        </div>
      </> : <><div className="rule-line"><span className="section-label">{sample.profile === 'gene-disease-validity' ? 'ClinGen-style validity' : 'Literature evidence'}</span></div>
        <ul className="checklist">{card?.checklist.map(item => <li key={item.label}>{item.passed ? <CircleCheck className="green" /> : <CircleDashed className="amber" />}
          <div><strong>{item.label}</strong><small>{item.detail.replaceAll('_', ' ')}</small></div></li>)}</ul>
        {card && <dl className="trace"><dt>Source fingerprint · SHA-256</dt><dd>{card.provenance.source_sha256}</dd>
          <dt>EvidPort citation</dt><dd>{card.provenance.citation}</dd><dt>Human review</dt><dd>{card.admission.human_review}</dd></dl>}
      </>}
    </div>
    <div className="exports"><button className="primary" disabled={!card} onClick={copy}><Copy size={15} />Copy Markdown</button>
      <button disabled={!card} onClick={() => { if (card) { downloadCard(card); notify('JSON audit card downloaded.') } }}><ArrowDownToLine size={15} />Download JSON</button>
    </div>
    {card?.semantic.quote_verified && <div className="audit-foot"><Check size={12} />Source-grounded quote <span>·</span> <code>{card.audit_id.slice(0, 8)}</code></div>}
  </section>
}
