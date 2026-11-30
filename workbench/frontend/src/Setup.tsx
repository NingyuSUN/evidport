import { useEffect, useRef, useState } from 'react'
import { Cable, Copy, X } from 'lucide-react'
import type { Config } from './types'

const clients = { claude_desktop: ['Claude Desktop', 'claude_desktop_config.json'], codex_cli: ['Codex CLI', '~/.codex/config.toml'], cursor: ['Cursor', '.cursor/mcp.json'] } as const
const placeholder = '/absolute/path/to/evidport'

export default function Setup({ config, onClose }: { config: Config; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [client, setClient] = useState<keyof Config>('claude_desktop')
  const [root, setRoot] = useState(placeholder)
  const [feedback, setFeedback] = useState('')
  useEffect(() => {
    const el = dialog.current!
    el.showModal()
    return () => el.close()
  }, [])
  const portable = config[client].includes(placeholder)
  const snippet = config[client].replaceAll(placeholder, () => JSON.stringify(root.trim()).slice(1, -1))
  return <dialog ref={dialog} className="setup-dialog" aria-labelledby="setup-heading" onCancel={onClose}
    onClick={e => { if (e.target === dialog.current) onClose() }}>
    <div className="setup-inner"><div className="modal-head"><h2 id="setup-heading"><Cable />MCP setup</h2><button aria-label="Close MCP setup" onClick={onClose}><X /></button></div>
      <p>Connect your client to EvidPort and the workbench’s BioAI validator adapter. Both use the local Python environment with the MCP extra installed.</p>
      <div className="client-list">{Object.entries(clients).map(([k, v]) => <button key={k} aria-pressed={k === client}
        onClick={() => { setClient(k as keyof Config); setFeedback('') }}>{v[0]}</button>)}</div>
      {portable && <label className="root-path">Absolute checkout path<input value={root} onChange={e => { setRoot(e.target.value); setFeedback('') }} /></label>}
      <div className="code-title">{clients[client][1]}</div><pre tabIndex={0}>{snippet}</pre>
      <div className="modal-actions"><span role="status">{feedback}</span><button className="primary" disabled={portable && (!root.trim().startsWith('/') || root.trim() === placeholder)}
        onClick={async () => { try { await navigator.clipboard.writeText(snippet); setFeedback('Configuration copied.') }
          catch { setFeedback('Select the configuration above to copy it manually.') } }}><Copy size={15} />Copy config</button></div>
    </div>
  </dialog>
}
