import type { FormEvent } from 'react'
import { useState } from 'react'
import type { Preset } from './types'

export default function ClaimEditor({ preset, apply, cancel }: {
  preset: Preset; apply: (p: Preset) => void; cancel: () => void
}) {
  const [subject, setSubject] = useState(preset.claim.subject)
  const [predicate, setPredicate] = useState(preset.claim.predicate)
  const [object, setObject] = useState(preset.claim.object)
  const [quote, setQuote] = useState(preset.quote)
  function submit(e: FormEvent) {
    e.preventDefault()
    const quoteUnchanged = quote === preset.quote
    apply({ ...preset, id: 'custom-' + crypto.randomUUID(), label: 'Edited claim and quote',
      first_sentence: quoteUnchanged ? preset.first_sentence : null,
      last_sentence: quoteUnchanged ? preset.last_sentence : null, quote,
      claim: { ...preset.claim, subject: subject.trim(), predicate, object: object.trim() } })
  }
  return <form className="claim-editor" onSubmit={submit}>
    <label>Subject<input required maxLength={4000} value={subject} onChange={e => setSubject(e.target.value)} /></label>
    <label>Predicate<input required maxLength={80} pattern="[a-z][a-z_]*" value={predicate} onChange={e => setPredicate(e.target.value)} /></label>
    <label>Object<input required maxLength={4000} value={object} onChange={e => setObject(e.target.value)} /></label>
    <label>Verbatim quote · {preset.block_id}<textarea required maxLength={4000} rows={3} value={quote} onChange={e => setQuote(e.target.value)} /></label>
    <div><button type="button" onClick={cancel}>Cancel</button><button className="primary" disabled={!subject.trim() || !object.trim() || !quote.trim()}>Evaluate edits</button></div>
  </form>
}
