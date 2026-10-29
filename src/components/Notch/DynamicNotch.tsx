import { useState, useEffect, useRef } from 'react'
import { Ghost, Loader2, CheckCircle2, ChevronDown, X, ExternalLink, Maximize2 } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import './DynamicNotch.css'

type NotchState = 'idle' | 'thinking' | 'active' | 'expanded' | 'completed'

export default function DynamicNotch() {
  const agentStatus = useAppStore((s) => s.agentStatus)
  const isTaskRunning = useAppStore((s) => s.isTaskRunning)
  const isThinking = useAppStore((s) => s.isThinking)
  const thinkingText = useAppStore((s) => s.thinkingText)
  const currentStepDescription = useAppStore((s) => s.currentStepDescription)
  const currentStepIndex = useAppStore((s) => s.currentStepIndex)
  const totalSteps = useAppStore((s) => s.totalSteps)
  const latestScreenshot = useAppStore((s) => s.latestScreenshot)
  const setActiveView = useAppStore((s) => s.setActiveView)

  const [notchState, setNotchState] = useState<NotchState>('idle')
  const [isManuallyExpanded, setIsManuallyExpanded] = useState(false)
  const [showCompleted, setShowCompleted] = useState(false)
  const [prevStepIndex, setPrevStepIndex] = useState(0)
  const notchRef = useRef<HTMLDivElement>(null)

  // Determine notch state based on app state
  useEffect(() => {
    if (isThinking && !isTaskRunning) {
      setNotchState('thinking')
      setIsManuallyExpanded(false)
    } else if (isTaskRunning) {
      setNotchState(isManuallyExpanded ? 'expanded' : 'active')
    } else if (showCompleted) {
      setNotchState('completed')
    } else {
      setNotchState('idle')
      setIsManuallyExpanded(false)
    }
  }, [isThinking, isTaskRunning, isManuallyExpanded, showCompleted])

  // Show completed state briefly after task finishes
  useEffect(() => {
    if (agentStatus !== 'working' && !isTaskRunning && prevStepIndex > 0) {
      setShowCompleted(true)
      const timer = setTimeout(() => {
        setShowCompleted(false)
        setPrevStepIndex(0)
      }, 3500)
      return () => clearTimeout(timer)
    }
    if (currentStepIndex > 0) {
      setPrevStepIndex(currentStepIndex)
    }
  }, [agentStatus, isTaskRunning, currentStepIndex])

  // Click outside to collapse expanded notch
  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (isManuallyExpanded && notchRef.current && !notchRef.current.contains(e.target as Node)) {
        setIsManuallyExpanded(false)
      }
    }
    document.addEventListener('mousedown', handleOutsideClick)
    return () => document.removeEventListener('mousedown', handleOutsideClick)
  }, [isManuallyExpanded])

  const toggleExpand = (e: React.MouseEvent) => {
    e.stopPropagation()
    if (notchState === 'active') {
      setIsManuallyExpanded(true)
    } else if (notchState === 'expanded') {
      setIsManuallyExpanded(false)
    }
  }

  const handleOpenLiveView = (e: React.MouseEvent) => {
    e.stopPropagation()
    setIsManuallyExpanded(false)
    setActiveView('liveview')
  }

  const progress = totalSteps > 0 ? (currentStepIndex / totalSteps) * 100 : 0

  return (
    <div ref={notchRef} className={`notch notch-${notchState}`} onClick={toggleExpand}>
      {/* Idle State — Sleek mini capsule with ghost */}
      {notchState === 'idle' && (
        <div className="notch-idle" title="GhostDesk — Ready">
          <Ghost size={12} strokeWidth={2.2} />
        </div>
      )}

      {/* Thinking State — Pulsing with thinking text */}
      {notchState === 'thinking' && (
        <div className="notch-thinking" title="Analyzing task & memory">
          <Loader2 size={13} className="notch-spinner" />
          <span className="notch-thinking-text">
            {thinkingText || 'Thinking...'}
          </span>
        </div>
      )}

      {/* Active State — Compact Dynamic Island pill in titlebar */}
      {notchState === 'active' && (
        <div className="notch-active" title="Click to expand live preview">
          <div className="notch-pulse-dot" />
          <span className="notch-step-info">
            Step {currentStepIndex}/{totalSteps}
          </span>
          <span className="notch-step-desc">
            {currentStepDescription || 'Executing...'}
          </span>
          <ChevronDown size={13} className="notch-expand-icon" />
          <div className="notch-progress-track">
            <div className="notch-progress-fill" style={{ width: `${progress}%` }} />
          </div>
        </div>
      )}

      {/* Expanded State — Sleek floating live view card */}
      {notchState === 'expanded' && (
        <div className="notch-expanded" onClick={(e) => e.stopPropagation()}>
          <div className="notch-expanded-header">
            <div className="notch-pulse-dot" />
            <span className="notch-step-info">
              Step {currentStepIndex}/{totalSteps}
            </span>
            <span className="notch-live-badge">Live</span>
            
            <div className="notch-header-actions">
              <button
                className="notch-action-btn"
                onClick={handleOpenLiveView}
                title="Open in full Live View tab"
              >
                <Maximize2 size={12} />
              </button>
              <button
                className="notch-action-btn notch-close-btn"
                onClick={toggleExpand}
                title="Collapse notch"
              >
                <X size={13} />
              </button>
            </div>
          </div>

          <div className="notch-expanded-body">
            <div className="notch-step-description">
              {currentStepDescription || 'Executing task...'}
            </div>
            
            {latestScreenshot ? (
              <div className="notch-screenshot" onClick={handleOpenLiveView}>
                <img
                  src={`data:image/png;base64,${latestScreenshot}`}
                  alt="Live execution preview"
                />
                <div className="notch-screenshot-overlay">
                  <span>Click to view full screen</span>
                </div>
              </div>
            ) : (
              <div className="notch-no-screenshot">
                <Loader2 size={16} className="notch-spinner" />
                <span>Streaming live screen...</span>
              </div>
            )}
          </div>

          <div className="notch-progress-track">
            <div className="notch-progress-fill" style={{ width: `${progress}%` }} />
          </div>
        </div>
      )}

      {/* Completed State — Brief success flash */}
      {notchState === 'completed' && (
        <div className="notch-completed">
          <CheckCircle2 size={13} strokeWidth={2.5} />
          <span>Task Complete</span>
        </div>
      )}
    </div>
  )
}
