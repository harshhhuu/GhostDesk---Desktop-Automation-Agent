import { useState, useRef, useCallback, useEffect } from 'react'
import { SendHorizonal, Sparkles, Square, Globe, RefreshCw, Link2 } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import './Chat.css'

export default function InputBar({ suggestedPrompt, onSuggestionLoaded }: { suggestedPrompt?: string; onSuggestionLoaded?: () => void }) {
  const [input, setInput] = useState('')
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const addMessage = useAppStore((s) => s.addMessage)
  const isTaskRunning = useAppStore((s) => s.isTaskRunning)
  const isThinking = useAppStore((s) => s.isThinking)
  const thinkingText = useAppStore((s) => s.thinkingText)
  const [browserTabs, setBrowserTabs] = useState<{ id: string; title: string; url: string; selected: boolean }[]>([])
  const [browserStatus, setBrowserStatus] = useState('')
  const [browserBusy, setBrowserBusy] = useState(false)
  const [isChromeConnected, setIsChromeConnected] = useState(false)

  useEffect(() => {
    if (!suggestedPrompt) return
    setInput(suggestedPrompt)
    inputRef.current?.focus()
    onSuggestionLoaded?.()
  }, [suggestedPrompt, onSuggestionLoaded])

  const connectChrome = async () => {
    setBrowserBusy(true)
    setBrowserStatus('Connecting to your signed-in Chrome…')
    try {
      const res = await fetch('http://127.0.0.1:8765/api/browser/connect', { method: 'POST' })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Could not connect to Chrome.')
      setBrowserTabs(data.tabs || [])
      setIsChromeConnected(true)
      setBrowserStatus(`Connected to your Chrome session${data.mode === 'demo' ? ' (demo profile)' : ''}.`)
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
    if (!text || isTaskRunning) return

    // Add user message locally for immediate UI update
    addMessage({
      id: `msg-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: new Date()
    })

    setInput('')

    // Send task command over WebSocket with conversation_id
    const wsSendMessage = useAppStore.getState().wsSendMessage
    let conversationId = useAppStore.getState().activeConversationId
    const user = useAppStore.getState().user
    const userId = user?.uid || 'guest'

    // If no conversation is active, auto-create one from the prompt
    if (!conversationId) {
      conversationId = `conv-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
      const autoTitle = text.length > 36 ? text.substring(0, 36) + '...' : text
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
      sent = wsSendMessage('task:start', { command: text, conversation_id: conversationId, user_id: userId })
    }
    
    if (!sent) {
      addMessage({
        id: `err-${Date.now()}`,
        role: 'assistant',
        content: "⚠️ **Connection Notice**: GhostDesk backend is currently reconnecting or busy. Please make sure the Python server is running, or wait a few seconds and send your message again.",
        timestamp: new Date()
      })
    }

    // Auto-update conversation title if it was "New Chat"
    const convs = useAppStore.getState().conversations
    const activeConv = convs.find(c => c.id === conversationId)
    if (activeConv && activeConv.title === 'New Chat' && conversationId) {
      const newTitle = text.length > 40 ? text.substring(0, 40) + '...' : text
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
  }, [input, isTaskRunning, addMessage])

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
    <div className="input-bar-container">
      {/* Quick Profile Selector Bar */}
      <div className="input-profile-bar">
        <div className="input-profile-pill">
          <Globe size={12} className="input-profile-icon" />
          <span className="input-profile-title">Chrome:</span>
          <button className="browser-connect-button" onClick={connectChrome} disabled={browserBusy} title="Attach to your currently open, signed-in Chrome">
            <Link2 size={13} /> {browserBusy ? 'Connecting…' : 'Connect current Chrome'}
          </button>
          {browserTabs.length > 0 && <>
            <select className="input-profile-select browser-tab-select" value={browserTabs.find(t => t.selected)?.id || ''} onChange={e => selectChromeTab(e.target.value)} title="Choose the Chrome tab GhostDesk will automate">
              {browserTabs.map(tab => <option key={tab.id} value={tab.id}>{tab.title || tab.url}</option>)}
            </select>
            <button className="browser-refresh-button" onClick={refreshChromeTabs} title="Refresh Chrome tabs"><RefreshCw size={13} /></button>
          </>}
        </div>
        {browserStatus && <span className="browser-connection-status" title={browserStatus}>{browserStatus}</span>}
      </div>

      <div className="input-bar">
        <Sparkles size={18} className="input-bar-icon" />
        <textarea
          ref={inputRef}
          className="input-bar-input"
          placeholder={
            isThinking
              ? (thinkingText || "Thinking and reviewing context...")
              : isTaskRunning
              ? "Task in progress..."
              : "Ask GhostDesk to do something..."
          }
          value={input}
          onChange={handleInput}
          onKeyDown={handleKeyDown}
          rows={1}
          disabled={isTaskRunning}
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
            className={`input-bar-send ${input.trim() ? 'active' : ''}`}
            onClick={handleSend}
            disabled={!input.trim()}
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
