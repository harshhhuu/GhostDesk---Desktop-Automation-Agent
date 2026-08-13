import {
  MessageSquare,
  Eye,
  ClipboardList,
  Wrench,
  Settings,
  Ghost
} from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import type { ViewType } from '../../stores/types'
import './Sidebar.css'

interface NavItem {
  id: ViewType
  label: string
  icon: React.ElementType
}

const navItems: NavItem[] = [
  { id: 'chat', label: 'Chat', icon: MessageSquare },
  { id: 'liveview', label: 'Live View', icon: Eye },
  { id: 'tasks', label: 'Tasks', icon: ClipboardList },
  { id: 'tools', label: 'Tools', icon: Wrench },
  { id: 'settings', label: 'Settings', icon: Settings }
]

export default function Sidebar() {
  const activeView = useAppStore((s) => s.activeView)
  const setActiveView = useAppStore((s) => s.setActiveView)
  const agentStatus = useAppStore((s) => s.agentStatus)
  const currentStepIndex = useAppStore((s) => s.currentStepIndex)
  const totalSteps = useAppStore((s) => s.totalSteps)
  const currentStepDescription = useAppStore((s) => s.currentStepDescription)
  const actionLog = useAppStore((s) => s.actionLog)

  const lastActions = actionLog.slice(-3)

  return (
    <aside className="sidebar">
      {/* Logo */}
      <div className="sidebar-logo">
        <div className="sidebar-logo-icon">
          <Ghost size={22} strokeWidth={2} />
        </div>
        <span className="sidebar-logo-text">GhostDesk</span>
      </div>

      {/* Navigation */}
      <nav className="sidebar-nav">
        {navItems.map((item) => {
          const Icon = item.icon
          const isActive = activeView === item.id
          return (
            <button
              key={item.id}
              className={`sidebar-nav-item ${isActive ? 'active' : ''}`}
              onClick={() => setActiveView(item.id)}
              title={item.label}
            >
              <Icon size={18} strokeWidth={isActive ? 2 : 1.5} />
              <span>{item.label}</span>
            </button>
          )
        })}
      </nav>

      {/* Divider */}
      <div className="sidebar-divider" />

      {/* Status */}
      <div className="sidebar-status">
        <div className="sidebar-status-row">
          <span className={`status-dot status-${agentStatus}`} />
          <span className="status-label">
            {agentStatus === 'idle' && 'Idle'}
            {agentStatus === 'working' && 'Working'}
            {agentStatus === 'error' && 'Error'}
            {agentStatus === 'offline' && 'Offline'}
          </span>
        </div>
        {agentStatus === 'working' && totalSteps > 0 && (
          <>
            <div className="sidebar-progress-text">
              Step {currentStepIndex}/{totalSteps}
            </div>
            <div className="sidebar-progress-bar">
              <div
                className="sidebar-progress-fill"
                style={{ width: `${(currentStepIndex / totalSteps) * 100}%` }}
              />
            </div>
            {currentStepDescription && (
              <div className="sidebar-step-desc">{currentStepDescription}</div>
            )}
          </>
        )}
      </div>

      {/* Mini Action Log */}
      {lastActions.length > 0 && (
        <>
          <div className="sidebar-divider" />
          <div className="sidebar-mini-log">
            {lastActions.map((entry) => (
              <div key={entry.id} className={`mini-log-entry log-${entry.level}`}>
                <span className="mini-log-icon">
                  {entry.level === 'success' && '✅'}
                  {entry.level === 'action' && '▶'}
                  {entry.level === 'error' && '❌'}
                  {entry.level === 'info' && '·'}
                </span>
                <span className="mini-log-text">{entry.message}</span>
              </div>
            ))}
          </div>
        </>
      )}
    </aside>
  )
}
