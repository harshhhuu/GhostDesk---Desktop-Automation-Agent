import { useState, useRef, useCallback } from 'react'
import { SendHorizonal, Sparkles } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import './Chat.css'

export default function InputBar() {
  const [input, setInput] = useState('')
  const [isSending, setIsSending] = useState(false)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const addMessage = useAppStore((s) => s.addMessage)

  const handleSend = useCallback(() => {
    const text = input.trim()
    if (!text || isSending) return

    // Add user message locally for immediate UI update
    addMessage({
      id: `msg-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: new Date()
    })

    setInput('')
    setIsSending(true)

    // Send task command over WebSocket
    const wsSendMessage = useAppStore.getState().wsSendMessage
    if (wsSendMessage) {
      wsSendMessage('task:start', { command: text })
    } else {
      console.error("WebSocket is not connected")
    }

    // Temporary unlock, backend handles actual execution state.
    setTimeout(() => setIsSending(false), 500)

    // Reset textarea height
    if (inputRef.current) {
      inputRef.current.style.height = 'auto'
    }
  }, [input, isSending, addMessage])

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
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
      <div className="input-bar">
        <Sparkles size={18} className="input-bar-icon" />
        <textarea
          ref={inputRef}
          className="input-bar-input"
          placeholder="Ask GhostDesk to do something..."
          value={input}
          onChange={handleInput}
          onKeyDown={handleKeyDown}
          rows={1}
          disabled={isSending}
        />
        <button
          className={`input-bar-send ${input.trim() ? 'active' : ''}`}
          onClick={handleSend}
          disabled={!input.trim() || isSending}
          title="Send (Enter)"
        >
          <SendHorizonal size={18} strokeWidth={2} />
        </button>
      </div>
      <div className="input-bar-hint">
        Press <kbd>Enter</kbd> to send · <kbd>Shift+Enter</kbd> for new line
      </div>
    </div>
  )
}
