import { useState } from 'react'
import { BookOpen, BoxSelect, Check, ChevronLeft, ChevronRight, FileText, Focus, ScanLine, ShieldAlert, SlidersHorizontal } from 'lucide-react'
import { modeLabels, type AuditCard, type Block, type DemoCase, type Mode, type Preset } from './types'

function Passage({ block, span }: { block: Block; span?: [number, number] | null }) {
  const chars = Array.from(block.text)
  if (!span) return <>{block.text}</>
  return <>{chars.slice(0, span[0]).join('')}<mark>{chars.slice(span[0], span[1]).join('')}</mark>{chars.slice(span[1]).join('')}</>
}

interface Props {
  sample: DemoCase; preset: Preset; card: AuditCard | null; mode: Mode; onMode: (m: Mode) => void
}

export default function SourceInspector({ sample, preset, card, mode, onMode }: Props) {
  const doc = sample.document
  const [pageIndex, setPage] = useState(() => doc.pages.findIndex(p => p.blocks.some(b => b.id === preset.block_id)))
  const [layout, setLayout] = useState(false)
  const page = doc.pages[pageIndex]
  const prov = card?.provenance
  const span = prov?.page_span
  const onQuotePage = page.number === prov?.page
  return <section className="panel source-panel" aria-labelledby="source-heading">
    <div className="panel-head"><h2 id="source-heading"><ScanLine /> Source inspector</h2>
      <div className="view-switch" aria-label="Source view">
        <button aria-pressed={!layout} onClick={() => setLayout(false)}><FileText />Text</button>
        <button aria-pressed={layout} onClick={() => setLayout(true)}><BoxSelect />Layout</button>
      </div>
    </div>
    <div className="document-bar"><span className="file-name"><FileText size={14} />{doc.id.toLowerCase()}.snapshot</span>
      <div className="pagination"><button aria-label="Previous page" disabled={!pageIndex} onClick={() => setPage(i => i - 1)}><ChevronLeft /></button>
        <span>Page {page.number} / {doc.pages.length}</span>
        <button aria-label="Next page" disabled={pageIndex === doc.pages.length - 1} onClick={() => setPage(i => i + 1)}><ChevronRight /></button></div>
    </div>
    <div className={'stage' + (layout ? ' map-stage' : '')}>
      {layout ? <div className="layout-map" aria-label={`Page ${page.number} bounding boxes in points`}>
        <div className="map-caption"><Focus size={13} /> Page geometry <span>{page.width} × {page.height} pt</span></div>
        <div className="map-sheet" style={{ aspectRatio: `${page.width}/${page.height}` }}>
          {page.blocks.map(b => <div key={b.id} className={'region' + (b.id === preset.block_id ? ' selected' : '')}
            style={{ left: b.bbox[0] / page.width * 100 + '%', top: b.bbox[1] / page.height * 100 + '%',
              width: (b.bbox[2] - b.bbox[0]) / page.width * 100 + '%', height: (b.bbox[3] - b.bbox[1]) / page.height * 100 + '%' }}>
            <strong>{b.label}</strong><span>{b.bbox.join(', ')}</span></div>)}
        </div>
      </div> : <article className="paper">
        <div className="journal"><span><BookOpen size={14} />{doc.collection}</span><small>{doc.edition}</small></div>
        <h3>{pageIndex === 0 ? doc.title : 'Supplementary material'}</h3>
        <p className="authors">{doc.authors}</p>
        <div className="paper-body">{page.blocks.map(b => <section className={b.id === preset.block_id ? 'focused passage' : 'passage'} key={b.id}>
          <span className="offset" title={`Page character offset ${b.start}`}>{String(b.start).padStart(4, '0')}</span>
          <h4>{b.label}</h4><p><Passage block={b} span={b.id === preset.block_id && onQuotePage ? prov?.block_span : null} /></p>
        </section>)}</div>
        <div className="folio"><span>Synthetic source · {doc.id}</span><span>{String(page.number).padStart(2, '0')}</span></div>
      </article>}
    </div>
    <div className="location-strip"><span><span className="swatch" />Quote locator</span>
      <code>{prov ? `p.${prov.page} / ${prov.block_id}` : '…'}</code>
      <code>{span ? `[${span[0]}, ${span[1]})` : '—'}</code>
      {prov && !onQuotePage && <button className="text-button" onClick={() => setPage(doc.pages.findIndex(p => p.number === prov.page))}>Show quote</button>}
    </div>
    <div className="policy"><label htmlFor="admission"><SlidersHorizontal size={15} />Admission mode</label>
      <select id="admission" value={mode} onChange={e => onMode(e.target.value as Mode)}>
        {Object.entries(modeLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></div>
    <div className="hazard-row"><span className="muted">OCR hazards</span>
      {card ? card.hazards.length ? card.hazards.map(flag => <span className={'tag ' + (flag === 'superscript_position_lost' ? 'rose' : 'amber')} key={flag}><ShieldAlert size={12} />{flag}</span>)
      : <span className="tag neutral"><Check size={12} />None detected</span> : '…'}</div>
  </section>
}
