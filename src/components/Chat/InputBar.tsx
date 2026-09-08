import { useState, useRef, useCallback, useEffect } from 'react'
import { SendHorizonal, Sparkles, Square, Globe } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import './Chat.css'

export default function InputBar() {
  const [input, setInput] = useState('')
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const addMessage = useAppStore((s) => s.addMessage)
  const isTaskRunning = useAppStore((s) => s.isTaskRunning)
  const isThinking = useAppStore((s) => s.isThinking)
  const thinkingText = useAppStore((s) => s.thinkingText)
  const [chromeProfiles, setChromeProfiles] = useState<{ folder: string; name: string; email: string }[]>([])
  const [selectedProfile, setSelectedProfile] = useState<string>('')

  // Load Chrome profiles on mount
  useEffect(() => {
    const loadProfiles = async () => {
      try {
        const res = await fetch('http://127.0.0.1:8765/api/chrome/profiles')
        const data = await res.json()
        if (data.profiles) setChromeProfiles(data.profiles)
        if (data.selected) setSelectedProfile(data.selected)
      } catch (err) {
        console.error('Failed to load Chrome profiles:', err)
      }
    }
    loadProfiles()
  }, [])

  const handleProfileChange = async (folder: string) => {
    setSelectedProfile(folder)
    try {
      await fetch('http://127.0.0.1:8765/api/settings/all', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chrome_profile: folder }),
      })
      const ws = useAppStore.getState().wsSendMessage
      if (ws) ws('settings:update', { chrome_profile: folder })
    } catch (err) {
      console.error('Failed to save profile selection:', err)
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

  const handleSend = useCallback(() => {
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

    // Send task command over WebSocket
    const wsSendMessage = useAppStore.getState().wsSendMessage
    if (wsSendMessage) {
      wsSendMessage('task:start', { command: text })
    } else {
      console.error("WebSocket is not connected")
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
      {chromeProfiles.length > 0 && (
        <div className="input-profile-bar">
          <div className="input-profile-pill">
            <Globe size={12} className="input-profile-icon" />
            <span className="input-profile-title">Chrome Profile:</span>
            <select
              className="input-profile-select"
              value={selectedProfile}
              onChange={(e) => handleProfileChange(e.target.value)}
              title="Chrome profile used for browser automation"
            >
              {chromeProfiles.map((p) => (
                <option key={p.folder} value={p.folder}>
                  {p.name} {p.email ? `(${p.email})` : ''}
                </option>
              ))}
              <option value="">GhostDesk Isolated (Guest Mode)</option>
            </select>
          </div>
        </div>
      )}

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

