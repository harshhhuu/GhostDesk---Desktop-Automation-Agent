import { useRef, useEffect } from 'react'
import { Brain, Ghost } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import MessageBubble from './MessageBubble'
import InputBar from './InputBar'
import './Chat.css'

export default function ChatView() {
  const messages = useAppStore((s) => s.messages)
  const isThinking = useAppStore((s) => s.isThinking)
  const thinkingText = useAppStore((s) => s.thinkingText)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  // Auto-scroll to bottom on new messages or thinking update
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isThinking, thinkingText])

  return (
    <div className="chat-view">
      <div className="chat-messages">
        <div className="chat-messages-inner">
          {messages.map((msg, index) => (
            <MessageBubble key={msg.id} message={msg} index={index} />
          ))}

          {/* Antigravity-style live thinking indicator */}
          {isThinking && (
            <div className="message-wrapper message-assistant">
              <div className="message-avatar">
                <Ghost size={16} strokeWidth={2} />
              </div>
              <div className="message-bubble bubble-assistant bubble-thinking">
                <div className="thinking-live-header">
                  <Brain size={15} className="thinking-brain-pulse" />
                  <span className="thinking-live-title">Thinking</span>
                  <span className="thinking-dots">
                    <span>.</span><span>.</span><span>.</span>
                  </span>
                </div>
                <div className="thinking-live-text">
                  {thinkingText || 'Analyzing task & conversational memory...'}
                </div>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </div>
      <InputBar />
    </div>
  )
}
