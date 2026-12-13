import { useState, useRef, useCallback, useEffect } from 'react'
import { SendHorizonal, Square, RefreshCw, Link2, Paperclip, X, FileText, Image as ImageIcon } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import './Chat.css'

interface TaskAttachment {
  id: string
  name: string
  path: string
  mime_type: string
  size: number
}

const MAX_FILES = 5
const MAX_FILE_SIZE = 20 * 1024 * 1024
const MAX_TOTAL_SIZE = 50 * 1024 * 1024
const ACCEPTED_FILES = '.pdf,.docx,.xlsx,.xlsm,.pptx,.csv,.txt,.md,.json,.png,.jpg,.jpeg,.webp'

export default function InputBar({ suggestedPrompt, onSuggestionLoaded }: { suggestedPrompt?: string; onSuggestionLoaded?: () => void }) {
  const [mode, setMode] = useState<'act' | 'ask'>(() => sessionStorage.getItem('ghostdesk-mode') === 'ask' ? 'ask' : 'act')
  const [input, setInput] = useState('')
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const addMessage = useAppStore((s) => s.addMessage)
  const isTaskRunning = useAppStore((s) => s.isTaskRunning)
  const isThinking = useAppStore((s) => s.isThinking)
  const thinkingText = useAppStore((s) => s.thinkingText)
  const [browserTabs, setBrowserTabs] = useState<{ id: string; title: string; url: string; selected: boolean }[]>([])
  const [browserStatus, setBrowserStatus] = useState('')
  const [browserBusy, setBrowserBusy] = useState(false)
  const [isChromeConnected, setIsChromeConnected] = useState(false)
  const [attachments, setAttachments] = useState<TaskAttachment[]>([])
  const [isUploading, setIsUploading] = useState(false)
  const [attachmentError, setAttachmentError] = useState('')

  useEffect(() => {
    if (!suggestedPrompt) return
    setInput(suggestedPrompt)
    inputRef.current?.focus()
    onSuggestionLoaded?.()
  }, [suggestedPrompt, onSuggestionLoaded])

  const connectChrome = async () => {
    setBrowserBusy(true)
    setBrowserStatus('Connecting to your browser…')
    try {
      const res = await fetch('http://127.0.0.1:8765/api/browser/connect', { method: 'POST' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Could not connect to Chrome.')
      setBrowserTabs(data.tabs || [])
      setIsChromeConnected(true)
      setBrowserStatus(data.mode === 'demo' ? 'Connected to the isolated GhostDesk browser.' : 'Connected to your Chrome session.')
    } catch (err) {
      setIsChromeConnected(false)
      setBrowserStatus(err instanceof Error ? err.message : 'Could not connect to Chrome.')
    } finally {
      setBrowserBusy(false)
    }
  }

  const refreshChromeTabs = async () => {
    try {
      const res = await fetch('http://127.0.0.1:8765/api/browser/tabs')
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Could not read Chrome tabs.')
      setBrowserTabs(data.tabs || [])
      setIsChromeConnected(true)
      setBrowserStatus(data.tabs?.length ? 'Chrome connected. Open tabs are kept up to date.' : 'Chrome is connected, but has no open tabs.')
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not read Chrome tabs.'
      setBrowserTabs([])
      setIsChromeConnected(false)
      setBrowserStatus(message)
    }
  }

  useEffect(() => {
    if (!isChromeConnected) return
    const timer = window.setInterval(() => { void refreshChromeTabs() }, 2000)
    return () => window.clearInterval(timer)
  }, [isChromeConnected])

  const selectChromeTab = async (tabId: string) => {
    try {
      const res = await fetch('http://127.0.0.1:8765/api/browser/tabs/select', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ tab_id: tabId }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Could not select that tab.')
      setBrowserTabs(data.tabs || [])
      setIsChromeConnected(true)
      setBrowserStatus(`Automation will use ${new URL(data.selected).hostname}.`)
    } catch (err) {
      if (err instanceof Error && /closed|connect/i.test(err.message)) {
        setBrowserTabs([])
        setIsChromeConnected(false)
      }
      setBrowserStatus(err instanceof Error ? err.message : 'Could not select that tab.')
    }
  }

  // Listen for focus-input IPC from global hotkey (Ctrl+Shift+G)
  useEffect(() => {
    if (window.electronAPI?.onFocusInput) {
      const cleanup = window.electronAPI.onFocusInput(() => {
        inputRef.current?.focus()
      })
      return cleanup
    }
  }, [])

  const handleSend = useCallback(async () => {
    const text = input.trim()
    if ((!text && attachments.length === 0) || isTaskRunning || isUploading) return
    const taskCommand = text || 'Please inspect the attached file(s) and help me with them.'
    const visibleMessage = attachments.length
      ? `${taskCommand}\n\n${attachments.map(file => `📎 ${file.name}`).join('\n')}`
      : taskCommand

    // Add user message locally for immediate UI update
    addMessage({
      id: `msg-${Date.now()}`,
      role: 'user',
      content: visibleMessage,
      timestamp: new Date()
    })

    // Send task command over WebSocket with conversation_id
    const wsSendMessage = useAppStore.getState().wsSendMessage
    let conversationId = useAppStore.getState().activeConversationId
    const user = useAppStore.getState().user
    const userId = user?.uid || 'guest'

    // If no conversation is active, auto-create one from the prompt
    if (!conversationId) {
      conversationId = `conv-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
      const autoTitle = taskCommand.length > 36 ? taskCommand.substring(0, 36) + '...' : taskCommand
      const newConv = {
        id: conversationId,
        user_id: userId,
        title: autoTitle,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString()
      }
      useAppStore.getState().addConversation(newConv)
      useAppStore.getState().setActiveConversation(conversationId)

      try {
        await fetch('http://127.0.0.1:8765/api/conversations', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: conversationId, user_id: userId, title: autoTitle }),
        })
      } catch (err) {
        console.error('Failed to pre-create conversation:', err)
      }
    }

    let sent = false
    if (wsSendMessage) {
      sent = wsSendMessage('task:start', { mode, command: taskCommand, attachments, conversation_id: conversationId, user_id: userId })
    }
    
    if (!sent) {
      addMessage({
        id: `err-${Date.now()}`,
        role: 'assistant',
        content: "⚠️ **Connection Notice**: GhostDesk backend is currently reconnecting or busy. Please make sure the Python server is running, or wait a few seconds and send your message again.",
        timestamp: new Date()
      })
      return
    } else {
      setInput('')
      setAttachments([])
      setAttachmentError('')
    }

    // Auto-update conversation title if it was "New Chat"
    const convs = useAppStore.getState().conversations
    const activeConv = convs.find(c => c.id === conversationId)
    if (activeConv && activeConv.title === 'New Chat' && conversationId) {
      const newTitle = taskCommand.length > 40 ? taskCommand.substring(0, 40) + '...' : taskCommand
      useAppStore.getState().updateConversationTitle(conversationId, newTitle)
      // Update in backend too
      fetch(`http://127.0.0.1:8765/api/conversations/${conversationId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: newTitle }),
      }).catch(console.error)
    }

    // Reset textarea height
    if (inputRef.current) {
      inputRef.current.style.height = 'auto'
    }
  }, [input, mode, attachments, isTaskRunning, isUploading, addMessage])

  const handleFiles = async (fileList: FileList | File[]) => {
    if (isUploading) return
    const selected = Array.from(fileList)
    setAttachmentError('')
    if (attachments.length + selected.length > MAX_FILES) {
      setAttachmentError(`Attach up to ${MAX_FILES} files per task.`)
      if (fileInputRef.current) fileInputRef.current.value = ''
      return
    }
    if (attachments.reduce((sum, file) => sum + file.size, 0) + selected.reduce((sum, file) => sum + file.size, 0) > MAX_TOTAL_SIZE) {
      setAttachmentError('Attachments can total up to 50 MB per task.')
      if (fileInputRef.current) fileInputRef.current.value = ''
      return
    }
    for (const file of selected) {
      if (file.size > MAX_FILE_SIZE) {
        setAttachmentError(`${file.name} is larger than the 20 MB per-file limit.`)
        if (fileInputRef.current) fileInputRef.current.value = ''
        return
      }
      const ext = file.name.toLowerCase().split('.').pop()
      if (!ext || !ACCEPTED_FILES.split(',').some(item => item === `.${ext}`)) {
        setAttachmentError(`${file.name} is not a supported file type.`)
        if (fileInputRef.current) fileInputRef.current.value = ''
        return
      }
    }

    setIsUploading(true)
    try {
      for (const file of selected) {
        const response = await fetch('http://127.0.0.1:8765/api/attachments', {
          method: 'POST',
          headers: { 'Content-Type': file.type || 'application/octet-stream', 'X-File-Name': encodeURIComponent(file.name) },
          body: file,
        })
        const data = await response.json()
        if (!response.ok) throw new Error(data.detail || `Could not attach ${file.name}.`)
        setAttachments(current => [...current, data as TaskAttachment])
      }
    } catch (error) {
      setAttachmentError(error instanceof Error ? error.message : 'Could not upload the selected file.')
    } finally {
      setIsUploading(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  const removeAttachment = (id: string) => {
    setAttachments(current => current.filter(file => file.id !== id))
    fetch(`http://127.0.0.1:8765/api/attachments/${id}`, { method: 'DELETE' }).catch(() => undefined)
  }

  const handleStop = useCallback(() => {
    const wsSendMessage = useAppStore.getState().wsSendMessage
    const activeTaskId = useAppStore.getState().activeTaskId
    if (wsSendMessage) {
      wsSendMessage('task:cancel', { taskId: activeTaskId })
    }
    useAppStore.getState().setTaskRunning(false)
    useAppStore.getState().setThinking(false)
    useAppStore.getState().setAgentStatus('idle')
  }, [])

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape' && isTaskRunning) {
      e.preventDefault()
      handleStop()
    } else if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value)
    // Auto-resize
    const el = e.target
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 120) + 'px'
  }

  return (
    <div
      className={`input-bar-container${isUploading ? ' is-uploading' : ''}`}
      onDragOver={event => { if (event.dataTransfer.types.includes('Files')) event.preventDefault() }}
      onDrop={event => {
        if (!event.dataTransfer.files.length) return
        event.preventDefault()
        void handleFiles(event.dataTransfer.files)
      }}
    >
      {/* Quick Profile Selector Bar */}
      <div className="input-profile-bar">
        <label className="input-profile-pill">
          <span className="input-profile-title">Mode</span>
          <select aria-label="Mode" className="input-profile-select" value={mode} disabled={isTaskRunning}
            onChange={event => {
              const next = event.target.value === 'ask' ? 'ask' : 'act'
              setMode(next)
              sessionStorage.setItem('ghostdesk-mode', next)
            }}>
            <option value="ask">Ask a question</option>
            <option value="act">Act with tools</option>
          </select>
        </label>
        {mode === 'act' && <div className="input-profile-pill">
          <button className="browser-connect-button" onClick={connectChrome} disabled={browserBusy} title="Connect the browser selected in Settings">
            <Link2 size={13} /> {browserBusy ? 'Connecting…' : 'Connect browser'}
          </button>
          {browserTabs.length > 0 && <>
            <select className="input-profile-select browser-tab-select" value={browserTabs.find(t => t.selected)?.id || ''} onChange={e => selectChromeTab(e.target.value)} title="Choose the Chrome tab GhostDesk will automate">
              {browserTabs.map(tab => <option key={tab.id} value={tab.id}>{tab.title || tab.url}</option>)}
            </select>
            <button className="browser-refresh-button" onClick={refreshChromeTabs} title="Refresh Chrome tabs"><RefreshCw size={13} /></button>
          </>}
        </div>}
        {mode === 'act' && browserStatus && <span className="browser-connection-status" title={browserStatus}>{browserStatus}</span>}
      </div>

      {attachments.length > 0 && (
        <div className="attachment-list" aria-label="Attached files">
          {attachments.map(file => (
            <span className="attachment-chip" key={file.id} title={`${file.name} · stored on this device`}>
              {file.mime_type.startsWith('image/') ? <ImageIcon size={14} /> : <FileText size={14} />}
              <span>{file.name}</span>
              <button type="button" onClick={() => removeAttachment(file.id)} aria-label={`Remove ${file.name}`} title="Remove attachment"><X size={13} /></button>
            </span>
          ))}
        </div>
      )}
      {isUploading && <span className="attachment-uploading" role="status">Adding files to this task…</span>}
      {attachmentError && <div className="attachment-error" role="alert">{attachmentError}</div>}

      <div className="input-bar">
        <button type="button" className="input-attach-button" onClick={() => fileInputRef.current?.click()} disabled={isTaskRunning || isUploading || attachments.length >= MAX_FILES} title="Attach files (PDF, Office documents, text, images; up to 5 files, 20 MB each)">
          <Paperclip size={17} />
        </button>
        <input ref={fileInputRef} className="attachment-file-input" type="file" accept={ACCEPTED_FILES} multiple onChange={event => event.target.files && void handleFiles(event.target.files)} />
        <textarea
          ref={inputRef}
          className="input-bar-input"
          aria-label="Message GhostDesk"
          placeholder={
            isThinking
              ? (thinkingText || "Thinking and reviewing context...")
              : isTaskRunning
              ? "Task in progress..."
              : mode === "ask" ? "Ask about a file or this conversation..." : "Ask GhostDesk to do something..."
          }
          value={input}
          onChange={handleInput}
          onKeyDown={handleKeyDown}
          rows={1}
          disabled={isTaskRunning || isUploading}
        />
        {isTaskRunning ? (
          <button
            className="input-bar-stop active"
            onClick={handleStop}
            title="Stop Task (Esc)"
          >
            <Square size={15} fill="currentColor" strokeWidth={0} />
          </button>
        ) : (
          <button
            className={`input-bar-send ${(input.trim() || attachments.length > 0) && !isUploading ? 'active' : ''}`}
            onClick={handleSend}
            disabled={(!input.trim() && attachments.length === 0) || isUploading}
            title="Send (Enter)"
          >
            <SendHorizonal size={18} strokeWidth={2} />
          </button>
        )}
      </div>
      <div className="input-bar-hint">
        {isTaskRunning ? (
          <>Press <kbd>Esc</kbd> or click <b>Stop</b> to cancel execution</>
        ) : (
          <>Press <kbd>Enter</kbd> to send · <kbd>Shift+Enter</kbd> for new line</>
        )}
      </div>
    </div>
  )
}
