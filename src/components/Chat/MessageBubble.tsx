import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Ghost, User, CheckCircle2, Circle, Loader2, Brain, ChevronDown, XCircle } from 'lucide-react'
import type { ChatMessage } from '../../stores/types'
import './Chat.css'

interface Props {
  message: ChatMessage
  index: number
}

export default function MessageBubble({ message, index }: Props) {
  const isUser = message.role === 'user'
  const isSystem = message.role === 'system'

  return (
    <div
      className={`message-wrapper ${isUser ? 'message-user' : 'message-assistant'}`}
      style={{ animationDelay: `${index * 30}ms` }}
    >
      {/* Avatar */}
      {!isUser && (
        <div className="message-avatar">
          <Ghost size={16} strokeWidth={2} />
        </div>
      )}

      <div className={`message-bubble ${isUser ? 'bubble-user' : 'bubble-assistant'}`}>
        {/* Collapsible Thinking/Reasoning block (Antigravity style) */}
        {message.reasoning && (
          <details className="thinking-accordion">
            <summary className="thinking-summary">
              <Brain size={14} className="thinking-icon" />
              <span>Thought Process</span>
              <ChevronDown size={13} className="thinking-chevron" />
            </summary>
            <div className="thinking-body">
              <Markdown remarkPlugins={[remarkGfm]}>{message.reasoning}</Markdown>
            </div>
          </details>
        )}

        {/* Text content */}
        <div className="message-content">
          <Markdown remarkPlugins={[remarkGfm]}>{message.content}</Markdown>
        </div>

        {/* Plan card */}
        {message.plan && (
          <div className="plan-card">
            <div className="plan-header">📋 Plan Generated</div>
            <div className="plan-steps">
              {message.plan.steps.map((step) => (
                <div
                  key={step.step}
                  className={`plan-step plan-step-${step.status}`}
                >
                  <span className="plan-step-icon">
                    {step.status === 'completed' && <CheckCircle2 size={15} />}
                    {step.status === 'running' && <Loader2 size={15} className="spin" />}
                    {step.status === 'pending' && <Circle size={15} />}
                    {step.status === 'failed' && <span className="plan-step-failed">✕</span>}
                    {step.status === 'blocked' && <XCircle size={15} />}
                  </span>
                  <span className="plan-step-text">{step.description}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Screenshot thumbnail */}
        {message.screenshot && (
          <div className="message-screenshot">
            <img
              src={`data:image/png;base64,${message.screenshot}`}
              alt="Ghost desktop screenshot"
            />
          </div>
        )}

        {/* Timestamp */}
        <div className="message-time">
          {(() => {
            if (!message.timestamp) return ''
            const d = message.timestamp instanceof Date ? message.timestamp : new Date(message.timestamp)
            return isNaN(d.getTime()) ? '' : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
          })()}
        </div>
      </div>

      {/* User avatar */}
      {isUser && (
        <div className="message-avatar message-avatar-user">
          <User size={16} strokeWidth={2} />
        </div>
      )}
    </div>
  )
}
