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

    // Add user message
    addMessage({
      id: `msg-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: new Date()
    })

    setInput('')
    setIsSending(true)

    // Simulate assistant response (will be replaced with WebSocket in Week 2)
    setTimeout(() => {
      addMessage({
        id: `msg-${Date.now()}-reply`,
        role: 'assistant',
        content: `Got it! I'll work on: **"${text}"**\n\nConnecting to the AI backend... *(WebSocket integration coming in Week 2)*`,
        timestamp: new Date()
      })
      setIsSending(false)
    }, 800)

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
