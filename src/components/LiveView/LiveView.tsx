import { Eye, MonitorPlay } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import './LiveView.css'

export default function LiveView() {
  const agentStatus = useAppStore((s) => s.agentStatus)
  const currentStepDescription = useAppStore((s) => s.currentStepDescription)
  const currentStepIndex = useAppStore((s) => s.currentStepIndex)
  const totalSteps = useAppStore((s) => s.totalSteps)
  const latestScreenshot = useAppStore((s) => s.latestScreenshot)

  const isActive = agentStatus === 'working'

  return (
    <div className="view-container">
      <div className="view-header">
        <Eye size={20} />
        <h2>Live View — Ghost Desktop</h2>
        {isActive && (
          <span className="liveview-badge">
            <span className="liveview-dot" />
            Live
          </span>
        )}
      </div>

      {latestScreenshot ? (
        <div className="liveview-content">
          {/* Live screenshot viewport */}
          <div className="liveview-viewport">
            <img
              src={`data:image/png;base64,${latestScreenshot}`}
              alt="Ghost desktop screenshot"
              className="liveview-screenshot"
            />
          </div>

          {/* Step info overlay */}
          {isActive && currentStepDescription && (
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
          <h3>{isActive ? 'Waiting for screenshots...' : 'No active task'}</h3>
          <p>
            {isActive
              ? 'Screenshots will appear here as steps complete.'
              : 'Start a task from the Chat view to see live screenshots of the ghost desktop here.'}
          </p>
        </div>
      )}
    </div>
  )
}
