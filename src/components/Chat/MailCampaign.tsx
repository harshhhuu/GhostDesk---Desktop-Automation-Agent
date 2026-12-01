import { create } from 'zustand'
import { useAppStore } from '../../stores/appStore'

type Contact = { name: string; email: string; subject: string; body: string; attachment?: string }
type Preview = { taskId: string; sender: string; contacts: Contact[]; skipped: string[]; canSend: boolean; newCampaign?: boolean; canResend?: boolean; blockedReason?: string }
export const useMailCampaign = create<{ preview: Preview | null; progress: string; submitted: boolean; setPreview: (p: Preview | null) => void; setProgress: (p: string) => void; submit: () => void }>((set) => ({
  preview: null, progress: '', submitted: false,
  setPreview: (preview) => set({ preview, submitted: false, progress: '' }),
  setProgress: (progress) => set({ progress }),
  submit: () => set({ submitted: true }),
}))

export default function MailCampaign() {
  const { preview, progress, submitted, submit } = useMailCampaign()
  const send = useAppStore(s => s.wsSendMessage)
  if (!preview) return null
  const decide = (accepted: boolean) => {
    if (!send) return
    if (send('mail:approve', { taskId: preview.taskId, accepted })) submit()
  }
  return <section className="message-bubble bubble-assistant" style={{ maxWidth: '100%', userSelect: 'text' }} aria-label="Mail campaign preview">
    <h3>Excel → Gmail: {preview.contacts.length} recipients</h3>
    <p>Sender: {preview.sender}</p>
    {preview.newCampaign && <p><strong>New campaign:</strong> Previously sent recipients are included again. Approving will send another copy of the messages shown below.</p>}
    <p>Review every message below. Approval applies only to these recipients and messages.</p>
    <div style={{ maxHeight: 320, overflowY: 'auto' }}>
      {preview.contacts.map(c => <details key={c.email}><summary>{c.name} — {c.email}</summary><strong>{c.subject}</strong><p style={{ whiteSpace: 'pre-wrap' }}>{c.body}</p>{c.attachment && <p>PDF attachment: {c.attachment}</p>}</details>)}
      {preview.skipped.length > 0 && <details open={preview.contacts.length === 0}><summary>{preview.skipped.length} excluded rows</summary>{preview.skipped.map((s, i) => <p key={i}>{s}</p>)}</details>}
    </div>
    {!preview.canSend && <p role="status">{preview.blockedReason || (preview.contacts.length === 0 ? 'No eligible recipients remain. See excluded rows above.' : 'Replace demo addresses with intended recipients in Excel before sending.')}</p>}
    {!submitted && <div style={{ display: 'flex', gap: 12, marginTop: 12 }}>
      {preview.canResend && <button disabled={!send} onClick={() => {
        if (send?.('mail:resend-preview', { taskId: preview.taskId })) submit()
      }}>Preview as new campaign</button>}
      <button disabled={!preview.canSend || !send} onClick={() => decide(true)}>Approve and send {preview.contacts.length} emails</button>
      <button onClick={() => decide(false)}>Cancel</button>
    </div>}
    <p role="status">{progress || (submitted ? 'Processing your decision…' : 'Waiting for your review')}</p>
  </section>
}
