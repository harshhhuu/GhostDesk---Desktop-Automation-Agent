import WorkflowReview from './WorkflowReview'
import MailCampaign from './MailCampaign'
import { useRef, useEffect, useState } from 'react'
import { Brain, Ghost, CheckCircle2, Loader2, XCircle, Circle } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import MessageBubble from './MessageBubble'
import InputBar from './InputBar'
import './Chat.css'

export default function ChatView() {
  const [demoPrompt, setDemoPrompt] = useState('')
  const messages = useAppStore((s) => s.messages)
  const isThinking = useAppStore((s) => s.isThinking)
  const thinkingText = useAppStore((s) => s.thinkingText)
  
  const isTaskRunning = useAppStore((s) => s.isTaskRunning)
  const activeTaskId = useAppStore((s) => s.activeTaskId)
  const tasks = useAppStore((s) => s.tasks)
  const activeTask = tasks.find(t => t.id === activeTaskId)
  const currentStepIndex = useAppStore((s) => s.currentStepIndex)
  const totalSteps = useAppStore((s) => s.totalSteps)
  const latestScreenshot = useAppStore((s) => s.latestScreenshot)
  const setActiveView = useAppStore((s) => s.setActiveView)

  const messagesEndRef = useRef<HTMLDivElement>(null)

  // Auto-scroll to bottom on new messages or thinking update
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isThinking, thinkingText, activeTask])

  return (
    <div className="chat-view">
      <div className="chat-messages">
        <div className="chat-messages-inner">
          {messages.map((msg, index) => (
            <MessageBubble key={msg.id} message={msg} index={index} />
          ))}

          {messages.length === 1 && messages[0]?.id === 'welcome' && (
            <div className="jury-demo-card">
              <div>
                <strong>Safe booking demo</strong>
                <p>Search RedBus, inspect live options, and stop at checkout before any payment.</p>
              </div>
              <button onClick={() => setDemoPrompt('Find buses from Mumbai to Pune for tomorrow. Compare the live options and take the booking as far as you safely can, but never submit payment. If seat choice or passenger details are needed, stop and tell me what is missing.')}>Load demo prompt</button>
            </div>
          )}

          {/* Antigravity-style live thinking indicator */}
          {isThinking && !isTaskRunning && (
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

          {/* Live Task Execution Widget */}
          {isTaskRunning && activeTask?.plan && (
            <div className="message-wrapper message-assistant">
              <div className="message-avatar">
                <Ghost size={16} strokeWidth={2} />
              </div>
              <div className="live-task-card">
                <div className="live-task-header">
                  <div className="live-task-pulse-dot" />
                  <span className="live-task-title">Executing Plan ({currentStepIndex}/{totalSteps || activeTask.plan.steps.length})</span>
                  <span className="live-task-badge">Live</span>
                </div>
                <div className="live-task-steps">
                  {activeTask.plan.steps.map((s) => (
                    <div key={s.step} className={`live-step-row live-step-${s.status}`}>
                      <span className="live-step-icon">
                        {s.status === 'completed' && <CheckCircle2 size={14} className="text-success" />}
                        {s.status === 'running' && <Loader2 size={14} className="spin text-accent" />}
                        {s.status === 'failed' && <XCircle size={14} className="text-danger" />}
                        {s.status === 'blocked' && <XCircle size={14} className="text-danger" />}
                        {s.status === 'pending' && <Circle size={14} className="text-muted" />}
                      </span>
                      <span className="live-step-desc">{s.description}</span>
                      <span className="live-step-tool-badge">{s.tool}</span>
                    </div>
                  ))}
                </div>
                {latestScreenshot && (
                  <div className="live-task-preview" onClick={() => setActiveView('liveview')}>
                    <img src={`data:image/png;base64,${latestScreenshot}`} alt="Live Execution" />
                    <div className="live-task-preview-overlay">
                      <span>Click to expand in Live View</span>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          <MailCampaign />
          <WorkflowReview />
          <div ref={messagesEndRef} />
        </div>
      </div>
      <InputBar suggestedPrompt={demoPrompt} onSuggestionLoaded={() => setDemoPrompt('')} />
    </div>
  )
}
