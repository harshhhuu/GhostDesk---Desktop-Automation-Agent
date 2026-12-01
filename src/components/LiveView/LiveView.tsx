import { useState, useEffect, useRef } from 'react'
import { Eye, MonitorPlay, Monitor, RefreshCw } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import './LiveView.css'

const LIVE_POLL_INTERVAL = 2000 // 2 seconds

interface LiveScreenData {
  foreground_app: string
  window_title: string
  screenshot_b64: string
}

export default function LiveView() {
  const agentStatus = useAppStore((s) => s.agentStatus)
  const currentStepDescription = useAppStore((s) => s.currentStepDescription)
  const currentStepIndex = useAppStore((s) => s.currentStepIndex)
  const totalSteps = useAppStore((s) => s.totalSteps)
  const latestScreenshot = useAppStore((s) => s.latestScreenshot)

  // Live desktop polling state
  const [liveData, setLiveData] = useState<LiveScreenData | null>(null)
  const [isLivePolling, setIsLivePolling] = useState(false)
  const [liveError, setLiveError] = useState<string | null>(null)
  const pollTimerRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const isTaskActive = agentStatus === 'working'

  // Poll live desktop screenshot from backend
  const fetchLiveScreen = async () => {
    try {
      const res = await fetch('http://127.0.0.1:8765/api/screen/live')
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data: LiveScreenData = await res.json()
      setLiveData(data)
      setLiveError(null)
    } catch (err) {
      setLiveError('Unable to reach backend')
    }
  }

  // Toggle live polling
  const toggleLivePolling = () => {
    if (isLivePolling) {
      // Stop polling
      if (pollTimerRef.current) {
        clearInterval(pollTimerRef.current)
        pollTimerRef.current = null
      }
      setIsLivePolling(false)
    } else {
      // Start polling
      setIsLivePolling(true)
      fetchLiveScreen() // Immediate first fetch
      pollTimerRef.current = setInterval(fetchLiveScreen, LIVE_POLL_INTERVAL)
    }
  }

  // Auto-start live desktop stream on mount
  useEffect(() => {
    fetchLiveScreen()
    setIsLivePolling(true)
    pollTimerRef.current = setInterval(fetchLiveScreen, LIVE_POLL_INTERVAL)
    return () => {
      if (pollTimerRef.current) {
        clearInterval(pollTimerRef.current)
      }
    }
  }, [])

  // Determine which screenshot to show: always prefer live data if polling is active, fallback to latestScreenshot
  const displayScreenshot = liveData?.screenshot_b64 || latestScreenshot

  const displayLabel = isTaskActive
    ? 'Task Execution'
    : liveData?.foreground_app || 'Desktop'

  const displayTitle = isTaskActive && currentStepDescription
    ? currentStepDescription
    : liveData?.window_title || ''

  return (
    <div className="view-container">
      <div className="view-header">
        <Eye size={20} />
        <h2>Live View — {isTaskActive ? 'Task Execution' : 'Your Desktop'}</h2>
        <div className="liveview-header-actions">
          {!isTaskActive && (
            <button
              className={`liveview-poll-btn ${isLivePolling ? 'active' : ''}`}
              onClick={toggleLivePolling}
              title={isLivePolling ? 'Stop live polling' : 'Start live desktop polling'}
            >
              <RefreshCw size={14} className={isLivePolling ? 'spin' : ''} />
              {isLivePolling ? 'Live' : 'Start Live'}
            </button>
          )}
          {(isTaskActive || isLivePolling) && (
            <span className="liveview-badge">
              <span className="liveview-dot" />
              Live
            </span>
          )}
        </div>
      </div>

      {displayScreenshot ? (
        <div className="liveview-content">
          {/* App info bar */}
          {liveData && !isTaskActive && (
            <div className="liveview-app-bar">
              <Monitor size={14} />
              <span className="liveview-app-name">{displayLabel}</span>
              {displayTitle && (
                <span className="liveview-window-title">— {displayTitle}</span>
              )}
            </div>
          )}

          {/* Live screenshot viewport */}
          <div className="liveview-viewport">
            <img
              src={`data:image/png;base64,${displayScreenshot}`}
              alt={isTaskActive ? 'Ghost desktop screenshot' : 'Live desktop screenshot'}
              className="liveview-screenshot"
            />
          </div>

          {/* Step info overlay (only during task execution) */}
          {isTaskActive && currentStepDescription && (
            <div className="liveview-overlay">
              <div className="liveview-step-info">
                <span className="liveview-step-badge">
                  Step {currentStepIndex}/{totalSteps}
                </span>
                <span className="liveview-step-desc">{currentStepDescription}</span>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="view-empty">
          <div className="view-empty-icon">
            <MonitorPlay size={48} strokeWidth={1.2} />
          </div>
          <h3>
            {isTaskActive
              ? 'Waiting for screenshots...'
              : isLivePolling
              ? 'Capturing desktop...'
              : 'No active view'}
          </h3>
          <p>
            {isTaskActive
              ? 'Screenshots will appear here as steps complete.'
              : 'Click "Start Live" to see your real desktop, or send a task from Chat.'}
          </p>
          {liveError && (
            <p className="liveview-error">{liveError}</p>
          )}
        </div>
      )}
    </div>
  )
}
