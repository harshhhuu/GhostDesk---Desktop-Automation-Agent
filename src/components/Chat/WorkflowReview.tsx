import { useEffect, useState } from 'react'
import { create } from 'zustand'
import { useAppStore } from '../../stores/appStore'
import './WorkflowReview.css'

type Field = {selector: string; label: string; type: string}
type Review = {taskId: string; token: string; kind: string; title: string; description?: string; url: string; fields?: Field[]; headers?: string[]; rows?: {row: number; data: Record<string, string>}[]; mapping?: Record<string, string>; submitSelector?: string; successSelector?: string}
export const useWorkflow = create<{review: Review | null; progress: string; setReview: (r: Review | null) => void; setProgress: (p: string) => void}>((set) => ({review: null, progress: '', setReview: review => set({review}), setProgress: progress => set({progress})}))

export default function WorkflowReview() {
  const {review, progress} = useWorkflow()
  const send = useAppStore(s => s.wsSendMessage)
  const [mapping, setMapping] = useState<Record<string, string>>({})
  const [submit, setSubmit] = useState(false)
  const [success, setSuccess] = useState('')
  const [waiting, setWaiting] = useState(false)
  useEffect(() => {
    setMapping(review?.mapping || {})
    setSuccess(review?.successSelector || '')
    setSubmit(false)
    setWaiting(false)
  }, [review?.token])
  if (!review && !progress) return null
  const ready = review?.kind === 'record' || (review?.fields?.every(f => mapping[f.selector]) && (!submit || (!!review.submitSelector && !!success.trim())))
  const answer = (accepted: boolean) => {
    if (!send || !review) return
    setWaiting(true)
    send('workflow:respond', {taskId: review.taskId, token: review.token, response: {accepted, mapping, submit, successSelector: success}})
  }
  return <section className="workflow-review" aria-label="Workflow review">
    <h3>{review?.title || 'Workflow progress'}</h3>
    {review && <>
      <p>{review.description}</p>
      <p className="workflow-url">Form: {review.url}</p>
      {review.kind === 'mapping' && <>
        <p>Map each recorded field to a spreadsheet column. All rows below will be processed.</p>
        {review.fields?.map(field => <label className="workflow-field" key={field.selector}>
          <span>{field.label} ({field.type})</span>
          <select value={mapping[field.selector] || ''} onChange={event => setMapping({...mapping, [field.selector]: event.target.value})}>
            <option value="">Choose column</option>
            {review.headers?.map(header => <option key={header}>{header}</option>)}
          </select>
        </label>)}
        <details><summary>Review {review.rows?.length} spreadsheet rows</summary><div className="workflow-rows"><table><thead><tr><th>Row</th>{review.headers?.map(h => <th key={h}>{h}</th>)}</tr></thead><tbody>{review.rows?.map(row => <tr key={row.row}><td>{row.row}</td>{review.headers?.map(h => <td key={h}>{row.data[h]}</td>)}</tr>)}</tbody></table></div></details>
        <label className="workflow-field"><span><input type="checkbox" checked={submit} onChange={e => setSubmit(e.target.checked)} /> Submit every mapped row after filling</span></label>
        {!submit && <p>Fill-only rehearsal: fields are filled and checked, but no Submit button is clicked.</p>}
        {submit && <>
          {!review.submitSelector && <p role="alert">No Submit control was recorded. Record it before submitting.</p>}
          <label className="workflow-field"><span>CSS selector for a success message that appears only after submission</span><input value={success} placeholder="#success" onChange={e => setSuccess(e.target.value)} /></label>
          <p>Only approve for a form you are authorized to submit. The workflow stops if success cannot be verified.</p>
        </>}
      </>}
      <div className="workflow-buttons">
        <button disabled={!ready || waiting || !send} onClick={() => answer(true)}>{review.kind === 'record' ? 'Finish recording' : submit ? 'Approve submissions' : 'Run fill-only rehearsal'}</button>
        <button disabled={waiting || !send} onClick={() => answer(false)}>Cancel</button>
      </div>
    </>}
    <p role="status">{waiting ? 'Processing your choice…' : progress}</p>
  </section>
}
