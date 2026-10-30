import WorkflowReview from './WorkflowReview'
import MailCampaign from './MailCampaign'
import { useRef, useEffect, useState, useCallback } from 'react'
import { Brain, Ghost, CheckCircle2, Loader2, XCircle, Circle, FileSpreadsheet, FileText, Paintbrush } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import MessageBubble from './MessageBubble'
import InputBar from './InputBar'
import purpleWorkspace from '../../assets/chat-hero/purple-workspace.jpg'
import spreadsheetDesk from '../../assets/chat-hero/spreadsheet-desk.jpg'
import writingWorkspace from '../../assets/chat-hero/writing-workspace.jpg'
import codeWorkspace from '../../assets/chat-hero/code-workspace.jpg'
import './Chat.css'

export default function ChatView() {
  const [suggestedPrompt, setSuggestedPrompt] = useState('')
  const [showEmptyState, setShowEmptyState] = useState(true)
  const messages = useAppStore((s) => s.messages)
  const isThinking = useAppStore((s) => s.isThinking)
  const thinkingText = useAppStore((s) => s.thinkingText)
  
  const isTaskRunning = useAppStore((s) => s.isTaskRunning)
  const activeTaskId = useAppStore((s) => s.activeTaskId)
  const tasks = useAppStore((s) => s.tasks)
  const activeTask = tasks.find(t => t.id === activeTaskId)
  const currentStepIndex = useAppStore((s) => s.currentStepIndex)
  const totalSteps = useAppStore((s) => s.totalSteps)
  const livePlanSteps = activeTask?.plan?.steps ?? []
  const liveStepTotal = totalSteps || livePlanSteps.length
  const liveProgress = liveStepTotal ? Math.min(100, Math.max(0, (currentStepIndex / liveStepTotal) * 100)) : 0
  const latestScreenshot = useAppStore((s) => s.latestScreenshot)
  const setActiveView = useAppStore((s) => s.setActiveView)

  const messagesEndRef = useRef<HTMLDivElement>(null)
  const skipIntroCompletionScroll = useRef(false)
  const isEmptyChat = messages.length === 0 || (messages.length === 1 && messages[0]?.id === 'welcome')
  const isEmptyStateExiting = showEmptyState && !isEmptyChat
  const clearSuggestedPrompt = useCallback(() => setSuggestedPrompt(''), [])

  useEffect(() => {
    if (isEmptyChat) setShowEmptyState(true)
  }, [isEmptyChat])

  // Auto-scroll to bottom on new messages or thinking update
  useEffect(() => {
    if (isEmptyChat || isEmptyStateExiting) return
    if (skipIntroCompletionScroll.current) {
      skipIntroCompletionScroll.current = false
      return
    }
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isThinking, thinkingText, activeTask, isEmptyChat, isEmptyStateExiting, showEmptyState])

  return (
    <div className="chat-view">
      <div className="chat-messages">
        <div className={`chat-messages-inner${isEmptyChat || showEmptyState ? ' is-empty' : ''}${isEmptyStateExiting ? ' is-exiting' : ''}`}>
          {(isEmptyChat || showEmptyState) && (
            <section
              className={`chat-empty-state${isEmptyStateExiting ? ' is-exiting' : ''}`}
              aria-labelledby="chat-empty-title"
              onAnimationEnd={(event) => {
                if (event.target === event.currentTarget && isEmptyStateExiting) {
                  skipIntroCompletionScroll.current = true
                  setShowEmptyState(false)
                }
              }}
            >
              <div className="empty-visual" aria-hidden="true">
                <div className="empty-photo empty-photo-one"><img src={purpleWorkspace} alt="" /></div>
                <div className="empty-photo empty-photo-two"><img src={spreadsheetDesk} alt="" /></div>
                <div className="empty-photo empty-photo-three"><img src={writingWorkspace} alt="" /></div>
                <div className="empty-photo empty-photo-four"><img src={codeWorkspace} alt="" /></div>
                <div className="empty-orb-halo" />
                <div className="empty-orb-core"><Ghost size={27} strokeWidth={1.7} /></div>
              </div>
              <div className="empty-state-copy">
                <span className="empty-state-eyebrow">YOUR DESKTOP ASSISTANT</span>
                <h1 id="chat-empty-title">What can I help you get done?</h1>
                <p>Give GhostDesk a task. It’ll show its work as it goes.</p>
              </div>
              <div className="empty-prompt-list" aria-label="Try a task">
                <button type="button" className="empty-prompt-chip" onClick={() => setSuggestedPrompt('Create a formatted Excel sheet with a table, clear headers, and a summary row')}>
                  <FileSpreadsheet size={16} />
                  <span>Create and format an Excel sheet</span>
                </button>
                <button type="button" className="empty-prompt-chip" onClick={() => setSuggestedPrompt('Format the open Word document with a title, headings, and a clean two-column layout')}>
                  <FileText size={16} />
                  <span>Polish the open Word document</span>
                </button>
                <button type="button" className="empty-prompt-chip" onClick={() => setSuggestedPrompt('Open Microsoft Paint and draw a colorful landscape with a sun, mountains, and a river')}>
                  <Paintbrush size={16} />
                  <span>Draw a scene in Paint</span>
                </button>
              </div>
              <span className="empty-state-footnote"><span /> Suggestions fill the composer; review before sending</span>
            </section>
          )}

          {!isEmptyChat && messages.filter((msg) => msg.id !== 'welcome').map((msg, index) => (
            <MessageBubble key={msg.id} message={msg} index={index} />
          ))}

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
                <div className="processing-progress-track" aria-hidden="true"><span className="processing-progress-sweep" /></div>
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
                <div className="live-task-progress" role="progressbar" aria-label="Task progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(liveProgress)}>
                  <span style={{ width: `${liveProgress}%` }} />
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
      <InputBar suggestedPrompt={suggestedPrompt} onSuggestionLoaded={clearSuggestedPrompt} />
    </div>
  )
}
