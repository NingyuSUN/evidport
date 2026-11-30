import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import bundleData from '../../public/demo-bundle.json'
import App from '../App'
import { cardKey } from '../data'
import type { Bundle, Mode } from '../types'

const bundle = bundleData as unknown as Bundle
const mode: Mode = 'hybrid_hazard_first'
let container: HTMLDivElement
let root: Root
let writeText: ReturnType<typeof vi.fn>

function response(data: unknown) { return new Response(JSON.stringify(data), { headers: { 'Content-Type': 'application/json' } }) }
function mockAPI(live: boolean, failAudit = false) {
  const fetcher = vi.fn(async (path: string, options?: RequestInit) => {
    if (path.endsWith('demo-bundle.json')) return response(bundle)
    if (!live) throw new TypeError('Offline')
    if (path === '/api/health') return response(bundle.health)
    if (path === '/api/mcp/config') return response(bundle.mcp)
    if (path === '/api/cases') return response(bundle.cases.map(c => ({ id: c.id })))
    if (path.startsWith('/api/cases/')) return response(bundle.cases.find(c => path.endsWith(c.id)))
    if (path === '/api/audit/evaluate') {
      if (failAudit) return new Response('', { status: 503 })
      const req = JSON.parse(String(options?.body))
      const c = bundle.cases.find(item => item.document.id === req.document.id)!
      const p = c.presets.find(item => item.claim.object === req.claim.object && item.claim.predicate === req.claim.predicate) || c.presets[0]
      return response(bundle.cards[cardKey(c, p, req.admission_mode, req.enable_semantic_support)])
    }
    throw new Error('Unexpected URL ' + path)
  })
  vi.stubGlobal('fetch', fetcher)
  return fetcher
}
async function mount() { await act(async () => { root.render(<App />) }) }
function button(name: string) {
  const el = [...container.querySelectorAll('button')].find(b => b.textContent?.includes(name) || b.getAttribute('aria-label') === name)
  if (!el) throw new Error('Missing button ' + name)
  return el
}
async function click(name: string) { await act(async () => { button(name).click() }) }
async function select(id: string, value: string) {
  await act(async () => {
    const el = container.querySelector<HTMLSelectElement>('#' + id)!
    el.value = value
    el.dispatchEvent(new Event('change', { bubbles: true }))
  })
}

beforeEach(() => {
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true)
  container = document.createElement('div')
  document.body.appendChild(container)
  root = createRoot(container)
  writeText = vi.fn().mockResolvedValue(undefined)
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })
  localStorage.clear()
})
afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('static workbench', () => {
  it('renders the source snapshot, exact span, and grounded verdict', async () => {
    const requests = mockAPI(false)
    await mount()
    expect(container.querySelector('h1')?.textContent).toBe('Evidence workbench')
    expect(container.textContent).toContain('Static demo')
    expect(container.querySelector('mark')?.textContent).toBe(bundle.cases[0].presets[0].quote)
    expect(container.querySelector('.verdict-title')?.textContent).toBe('Supported')
    expect(container.textContent).toContain('No rule findings')
    expect(requests.mock.calls.some(([url]) => url.endsWith('demo-bundle.json'))).toBe(true)
  })
  it('changes cases, presets and semantic settings using recorded results', async () => {
    const requests = mockAPI(false)
    await mount()
    await click('Effect estimate')
    expect(container.querySelector('.verdict-title')?.textContent).toBe('Contradicted')
    expect(container.querySelector('tbody')?.textContent).toContain('BEV027')
    await select('preset', 'corrected')
    expect(container.querySelector('.verdict-title')?.textContent).toBe('Supported')
    await click('Enable semantic support')
    expect(container.querySelector('.verdict-title')?.textContent).toBe('Disabled')
    expect(requests.mock.calls.filter(([url]) => url === '/api/audit/evaluate')).toHaveLength(0)
  })
  it('displays the real numeric OCR flag and applies positional admission', async () => {
    mockAPI(false)
    await mount()
    await click('Registry transcription')
    expect(container.querySelector('.hazard-row')?.textContent).toContain('superscript_position_lost')
    expect(container.querySelector('mark')?.textContent).toContain('-\n')
    expect(container.querySelector('tbody')?.textContent).toContain('BEV015')
    await select('preset', 'position')
    await select('admission', 'prefer_sentence_positions')
    expect(container.querySelector('.detail-lines')?.textContent).toContain('sentence position')
    expect(container.querySelector('tbody')?.textContent).toContain('BEV007')
    await click('Evidence checklist')
    expect(container.querySelector('.checklist')?.textContent).toContain('Quote admission')
    expect(container.textContent).toContain('ClinGen-style validity')
  })
  it('navigates pages, geometry and theme', async () => {
    mockAPI(false)
    await mount()
    await click('Next page')
    expect(container.querySelector('mark')).toBeNull()
    expect(container.textContent).toContain('Supplementary material')
    await click('Show quote')
    await click('Layout')
    expect(container.querySelector('.region.selected')?.textContent).toContain('54, 316, 558, 400')
    await click('Switch to light theme')
    expect(document.documentElement.dataset.theme).toBe('light')
  })
  it('copies Markdown and downloads the selected full JSON audit', async () => {
    mockAPI(false)
    await mount()
    await click('Effect estimate')
    const card = bundle.cards['effect-estimate/transcribed/hybrid_hazard_first/true']
    await click('Copy Markdown')
    expect(writeText).toHaveBeenCalledWith(card.markdown)
    const makeURL = vi.fn((_blob: Blob) => 'blob:card')
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: makeURL })
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: vi.fn() })
    const download = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      expect(this.download).toBe(`audit-${card.audit_id}.json`)
    })
    await click('Download JSON')
    expect(download).toHaveBeenCalledOnce()
    const blob: Blob = makeURL.mock.lastCall![0]
    const reader = new FileReader()
    const text = new Promise<string>(resolve => { reader.onload = () => resolve(String(reader.result)) })
    reader.readAsText(blob)
    expect(JSON.parse(await text)).toEqual(card)
  })
  it('generates client-specific MCP configuration for a local checkout', async () => {
    Object.defineProperties(HTMLDialogElement.prototype, {
      showModal: { configurable: true, value() { this.open = true } },
      close: { configurable: true, value() { this.open = false } },
    })
    mockAPI(false)
    await mount()
    await click('MCP setup')
    await click('Codex CLI')
    expect(container.querySelector('pre')?.textContent).toContain('[mcp_servers.bioai-evidence-validator]')
    const input = container.querySelector<HTMLInputElement>('dialog input')!
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, '/local/evidport')
      input.dispatchEvent(new Event('input', { bubbles: true }))
    })
    await click('Copy config')
    expect(writeText.mock.lastCall?.[0]).toContain('/local/evidport/.venv/bin/python')
    expect(writeText.mock.lastCall?.[0]).toContain('/local/evidport/workbench/backend/src')
    await click('Close MCP setup')
    expect(container.querySelector('dialog')).toBeNull()
  })
})

describe('live workbench', () => {
  it('discovers the API, posts the selected document, and submits edits', async () => {
    const requests = mockAPI(true)
    await mount()
    expect(container.textContent).toContain('Live API')
    const call = requests.mock.calls.find(([url]) => url === '/api/audit/evaluate')
    expect(JSON.parse(String(call?.[1]?.body)).document).toEqual(bundle.cases[0].document)
    await click('Edit')
    await act(async () => {
      const input = container.querySelector<HTMLInputElement>('.claim-editor input')!
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, 'Edited variant')
      input.dispatchEvent(new Event('input', { bubbles: true }))
    })
    await click('Evaluate edits')
    const last = requests.mock.calls.filter(([url]) => url === '/api/audit/evaluate').at(-1)
    expect(JSON.parse(String(last?.[1]?.body)).claim.subject).toBe('Edited variant')
  })
  it('recovers the current selection from the static bundle when the API disconnects', async () => {
    mockAPI(true, true)
    await mount()
    expect(container.textContent).toContain('Static demo')
    expect(container.querySelector('.verdict-title')?.textContent).toBe('Supported')
  })
})
