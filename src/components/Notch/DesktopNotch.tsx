import { useState, useEffect, useRef } from 'react'
import { Ghost, Loader2, CheckCircle2, ChevronDown, X, Maximize2, ExternalLink } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import { useWebSocket } from '../../hooks/useWebSocket'
import './DesktopNotch.css'

type NotchState = 'idle' | 'thinking' | 'active' | 'expanded' | 'completed'

export default function DesktopNotch() {
  // Connect to WebSocket so this floating desktop window receives live task updates
  useWebSocket()

  const agentStatus = useAppStore((s) => s.agentStatus)
  const isTaskRunning = useAppStore((s) => s.isTaskRunning)
  const isThinking = useAppStore((s) => s.isThinking)
  const thinkingText = useAppStore((s) => s.thinkingText)
  const currentStepDescription = useAppStore((s) => s.currentStepDescription)
  const currentStepIndex = useAppStore((s) => s.currentStepIndex)
  const totalSteps = useAppStore((s) => s.totalSteps)
  const latestScreenshot = useAppStore((s) => s.latestScreenshot)

  const [notchState, setNotchState] = useState<NotchState>('idle')
  const [isManuallyExpanded, setIsManuallyExpanded] = useState(false)
  const [showCompleted, setShowCompleted] = useState(false)
  const prevRunningRef = useRef(false)

  // Ensure transparent background for frameless desktop notch
  useEffect(() => {
    document.documentElement.style.background = 'transparent'
    document.body.style.background = 'transparent'
    document.body.style.margin = '0'
    document.body.style.padding = '0'
    document.body.style.overflow = 'hidden'
  }, [])

  // Show completed state briefly after task finishes
  useEffect(() => {
    if (prevRunningRef.current && !isTaskRunning) {
      setShowCompleted(true)
      const timer = setTimeout(() => {
        setShowCompleted(false)
      }, 3500)
      prevRunningRef.current = false
      return () => clearTimeout(timer)
    }
    if (isTaskRunning) {
      prevRunningRef.current = true
    }
  }, [isTaskRunning])

  // Determine notch state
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

  // Dynamically resize Electron floating window bounds to fit state smoothly
  useEffect(() => {
    if (!window.electronAPI?.resizeNotch) return

    switch (notchState) {
      case 'idle':
        window.electronAPI.resizeNotch({ width: 72, height: 26 })
        break
      case 'thinking':
        window.electronAPI.resizeNotch({ width: 280, height: 28 })
        break
      case 'active':
        window.electronAPI.resizeNotch({ width: 360, height: 28 })
        break
      case 'expanded':
        window.electronAPI.resizeNotch({ width: 400, height: 250 })
        break
      case 'completed':
        window.electronAPI.resizeNotch({ width: 140, height: 26 })
        break
    }
  }, [notchState])

  const handleOpenApp = (e: React.MouseEvent) => {
    e.stopPropagation()
    window.electronAPI?.showMainWindow?.()
  }

  const toggleExpand = (e: React.MouseEvent) => {
    e.stopPropagation()
    if (notchState === 'active') {
      setIsManuallyExpanded(true)
    } else if (notchState === 'expanded') {
      setIsManuallyExpanded(false)
    } else if (notchState === 'idle') {
      // Clicking idle notch brings GhostDesk main window up
      handleOpenApp(e)
    }
  }

  const progress = totalSteps > 0 ? (currentStepIndex / totalSteps) * 100 : 0

  return (
    <div className={`desktop-notch desktop-notch-${notchState}`} onClick={toggleExpand}>
      {/* ── 1. Idle State: Clean micro-capsule ── */}
      {notchState === 'idle' && (
        <div className="dnotch-idle" title="GhostDesk — Click to open app">
          <Ghost size={12} strokeWidth={2.4} className="dnotch-icon-ghost" />
          <span className="dnotch-brand">Ghost</span>
        </div>
      )}

      {/* ── 2. Thinking State: Subtle glowing pill with live planning stage ── */}
      {notchState === 'thinking' && (
        <div className="dnotch-thinking" title="GhostDesk is analyzing your command">
          <Loader2 size={13} className="dnotch-spinner" />
          <span className="dnotch-thinking-text">
            {thinkingText || 'Thinking & planning...'}
          </span>
        </div>
      )}

      {/* ── 3. Active State: Compact progress bar on top of screen ── */}
      {notchState === 'active' && (
        <div className="dnotch-active" title="Click to expand live mini view">
          <div className="dnotch-pulse-dot" />
          <span className="dnotch-step-badge">
            {currentStepIndex}/{totalSteps}
          </span>
          <span className="dnotch-desc">
            {currentStepDescription || 'Executing task in background...'}
          </span>
          <ChevronDown size={13} className="dnotch-icon-dim" />
          <div className="dnotch-progress-track">
            <div className="dnotch-progress-fill" style={{ width: `${progress}%` }} />
          </div>
        </div>
      )}

      {/* ── 4. Expanded State: Floating mini live card with live screenshot ── */}
      {notchState === 'expanded' && (
        <div className="dnotch-expanded" onClick={(e) => e.stopPropagation()}>
          <div className="dnotch-expanded-header">
            <div className="dnotch-pulse-dot" />
            <span className="dnotch-step-badge">
              Step {currentStepIndex}/{totalSteps}
            </span>
            <span className="dnotch-live-tag">Live Task</span>

            <div className="dnotch-header-actions">
              <button
                className="dnotch-btn"
                onClick={handleOpenApp}
                title="Open full GhostDesk app"
              >
                <ExternalLink size={12} />
                <span>Open App</span>
              </button>
              <button
                className="dnotch-btn dnotch-close-btn"
                onClick={toggleExpand}
                title="Collapse notch to pill"
              >
                <X size={13} />
              </button>
            </div>
          </div>

          <div className="dnotch-expanded-body">
            <div className="dnotch-step-desc-expanded">
              {currentStepDescription || 'Task running on your desktop...'}
            </div>

            {latestScreenshot ? (
              <div className="dnotch-screenshot-frame" onClick={handleOpenApp} title="Click to open GhostDesk">
                <img
                  src={`data:image/png;base64,${latestScreenshot}`}
                  alt="Live execution view"
                />
                <div className="dnotch-frame-overlay">
                  <span>Open in GhostDesk</span>
                </div>
              </div>
            ) : (
              <div className="dnotch-empty-stream">
                <Loader2 size={16} className="dnotch-spinner" />
                <span>Streaming live screen...</span>
              </div>
            )}
          </div>

          <div className="dnotch-progress-track">
            <div className="dnotch-progress-fill" style={{ width: `${progress}%` }} />
          </div>
        </div>
      )}

      {/* ── 5. Completed State: Quick success flash ── */}
      {notchState === 'completed' && (
        <div className="dnotch-completed">
          <CheckCircle2 size={13} strokeWidth={2.4} />
          <span>Task Complete</span>
        </div>
      )}
    </div>
  )
}

