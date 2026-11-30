import { useCallback, useEffect, useState } from 'react'
import { Activity, ArrowUpRight, Cable, Check, ChevronRight, CircleDot, Dna, FolderOpen, Layers3, LayoutDashboard, Moon, ScanText, Sun, Unplug } from 'lucide-react'
import AuditInspector from './AuditInspector'
import SourceInspector from './SourceInspector'
import Setup from './Setup'
import { cardKey, liveAudit, loadCatalog, loadStatic, replay } from './data'
import type { AuditCard, Catalog, Mode, Preset } from './types'

export default function App() {
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [caseId, setCaseId] = useState('')
  const [presetId, setPresetId] = useState('')
  const [custom, setCustom] = useState<Preset | null>(null)
  const [mode, setMode] = useState<Mode>('hybrid_hazard_first')
  const [semantic, setSemantic] = useState(true)
  const [live, setLive] = useState<{ key: string; card: AuditCard } | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [setup, setSetup] = useState(false)
  const [message, setMessage] = useState('')
  const [light, setLight] = useState(() => { try { return localStorage.getItem('evidport-theme') === 'light' } catch { return false } })
  const notify = useCallback((s: string) => setMessage(s), [])

  useEffect(() => {
    const cancel = new AbortController()
    loadCatalog(cancel.signal).then(value => { if (!cancel.signal.aborted) setCatalog(value) })
      .catch(() => { if (!cancel.signal.aborted) setError('Could not load the case library. Check the API or the exported demo bundle.') })
    return () => cancel.abort()
  }, [attempt])
  useEffect(() => {
    document.documentElement.dataset.theme = light ? 'light' : 'dark'
    try { localStorage.setItem('evidport-theme', light ? 'light' : 'dark') } catch { /* Storage is optional. */ }
  }, [light])
  useEffect(() => {
    if (!message) return
    const t = window.setTimeout(() => setMessage(''), 4000)
    return () => clearTimeout(t)
  }, [message])
  const sample = catalog?.cases.find(c => c.id === caseId) || catalog?.cases[0]
  const preset = catalog?.source === 'live' && custom?.id === presetId ? custom : sample?.presets.find(p => p.id === presetId) || sample?.presets[0]
  const key = sample && preset ? cardKey(sample, preset, mode, semantic) : ''
  useEffect(() => {
    if (catalog?.source !== 'live' || !sample || !preset) return
    const cancel = new AbortController()
    const signal = cancel.signal
    async function run() {
      try {
        const value = await liveAudit(sample!, preset!, mode, semantic, signal)
        if (!signal.aborted) setLive({ key, card: value })
      } catch {
        if (signal.aborted) return
        if (preset?.id.startsWith('custom-')) {
          setError('The live API could not evaluate this edit. Check the input or reconnect and retry.')
          return
        }
        try {
          const offline = await loadStatic(signal)
          replay(offline, key)
          if (!signal.aborted) { setCatalog(offline); notify('Live audit unavailable. Showing the recorded demo.') }
        } catch {
          if (!signal.aborted) setError('The audit could not be loaded from the API or the demo bundle.')
        }
      }
    }
    void run()
    return () => cancel.abort()
  }, [catalog, sample, preset, mode, semantic, key, notify])
  const card = catalog?.source === 'static' ? catalog.cards?.[key] || null : live?.key === key ? live.card : null
  const icons = { green: Dna, rose: Activity, amber: ScanText }
  const staticMode = catalog?.source === 'static'
  function retry() { setError(''); setCatalog(null); setLive(null); setAttempt(n => n + 1) }
  return <>
    <header className="masthead"><div className="mast-inner">
      <div className="brand"><div className="brand-mark"><Layers3 size={25} strokeWidth={2.1} /></div>EvidPort</div>
      <span className="mast-divider" /><span className="workspace-nav"><LayoutDashboard size={14} />Workbench</span>
      <div className="header-tools"><span className={'connection ' + (staticMode ? 'offline' : '')}><i className="dot" />{catalog ? staticMode ? 'Static demo' : 'Live API' : 'Connecting'}</span>
        <button className="setup-button" disabled={!catalog} onClick={() => setSetup(true)}><Cable size={15} />MCP setup<ArrowUpRight size={13} /></button>
        <button className="theme-button" aria-label={`Switch to ${light ? 'dark' : 'light'} theme`} onClick={() => setLight(!light)}>{light ? <Moon /> : <Sun />}</button></div>
    </div></header>
    <main><div className="workspace-heading"><div><h1>Evidence workbench</h1><p>Inspect source provenance, quotation hazards, and claim support.</p></div>
      {catalog && <span className="library-count"><FolderOpen size={15} />{catalog.cases.length} demo cases</span>}</div>
      {error && <div className="error" role="alert"><Unplug />{error}<button onClick={retry}>Retry</button></div>}
      {!catalog && !error && <p className="loading" role="status">Opening evidence library…</p>}
      {catalog && sample && preset && <>
        <nav className="case-library" aria-label="Demo cases">{catalog.cases.map(c => {
          const Icon = icons[c.accent]
          return <button key={c.id} className={'case-button ' + (sample.id === c.id ? 'active' : '')}
            aria-pressed={sample.id === c.id} onClick={() => { setCaseId(c.id); setCustom(null); setPresetId(''); setError('') }}>
            <span className={`case-symbol ${c.accent}`}><Icon size={22} strokeWidth={1.7} /></span>
            <span className="case-titles"><span className="case-code">{c.document.id}<span> / </span>{c.category}</span><strong>{c.title}</strong></span>
            <ChevronRight className="case-arrow" size={15} /></button>
        })}</nav>
        <div className="inspectors">
          <SourceInspector key={sample.id + '/' + preset.id} sample={sample} preset={preset} card={card} mode={mode} onMode={setMode} />
          <AuditInspector key={sample.id} sample={sample} preset={preset} card={card} onPreset={id => { setError(''); setPresetId(id) }}
            onEdit={catalog.source === 'live' ? p => { setError(''); setCustom(p); setPresetId(p.id) } : undefined} semantic={semantic} onSemantic={() => setSemantic(v => !v)} notify={notify} busy={!card && !error} />
        </div>
        <footer><span><CircleDot size={13} />Synthetic curation workspace</span>
          <span>EvidPort {catalog.health.versions.evidport}<b>/</b>BioAI Validator {catalog.health.versions.bioevidence_validator}</span></footer>
      </>}
    </main>
    {setup && catalog && <Setup config={catalog.mcp} onClose={() => setSetup(false)} />}
    {message && <div className="toast" role="status"><Check size={16} />{message}</div>}
  </>
}
