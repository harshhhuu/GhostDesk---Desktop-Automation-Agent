import { ClipboardList, CheckCircle2, XCircle, Loader2, Clock, ChevronDown, ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { useAppStore } from '../../stores/appStore'
import type { Task, PlanStep } from '../../stores/types'
import '../LiveView/LiveView.css'
import './TaskHistory.css'

function StepStatusIcon({ status }: { status: PlanStep['status'] }) {
  switch (status) {
    case 'completed': return <CheckCircle2 size={14} className="step-icon-completed" />
    case 'failed': return <XCircle size={14} className="step-icon-failed" />
    case 'running': return <Loader2 size={14} className="step-icon-running spin" />
    default: return <Clock size={14} className="step-icon-pending" />
  }
}

function TaskCard({ task }: { task: Task }) {
  const [expanded, setExpanded] = useState(false)

  const statusBadge = {
    planning: { label: 'Planning', className: 'badge-planning' },
    running: { label: 'Running', className: 'badge-running' },
    completed: { label: 'Completed', className: 'badge-completed' },
    failed: { label: 'Failed', className: 'badge-failed' },
    cancelled: { label: 'Cancelled', className: 'badge-cancelled' },
  }[task.status]

  const stepsCompleted = task.plan?.steps.filter(s => s.status === 'completed').length ?? 0
  const stepsTotal = task.plan?.steps.length ?? 0

  return (
    <div className={`task-card task-card-${task.status}`}>
      <div className="task-card-header" onClick={() => setExpanded(!expanded)}>
        <div className="task-card-left">
          {expanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
          <span className="task-card-command">{task.command}</span>
        </div>
        <div className="task-card-right">
          {stepsTotal > 0 && (
            <span className="task-card-progress">{stepsCompleted}/{stepsTotal} steps</span>
          )}
          <span className={`task-badge ${statusBadge.className}`}>{statusBadge.label}</span>
        </div>
      </div>

      {expanded && task.plan && task.plan.steps.length > 0 && (
        <div className="task-card-steps">
          {task.plan.steps.map((step) => (
            <div key={step.step} className={`task-step task-step-${step.status}`}>
              <StepStatusIcon status={step.status} />
              <span className="task-step-tool">{step.tool}</span>
              <span className="task-step-desc">{step.description}</span>
            </div>
          ))}
        </div>
      )}

      <div className="task-card-footer">
        <span className="task-card-time">
          {task.startedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          {' · '}
          {task.startedAt.toLocaleDateString([], { month: 'short', day: 'numeric' })}
        </span>
      </div>
    </div>
  )
}

export default function TaskHistory() {
  const tasks = useAppStore((s) => s.tasks)

  return (
    <div className="view-container">
      <div className="view-header">
        <ClipboardList size={20} />
        <h2>Task History</h2>
        {tasks.length > 0 && (
          <span className="task-count">{tasks.length} task{tasks.length !== 1 ? 's' : ''}</span>
        )}
      </div>

      {tasks.length === 0 ? (
        <div className="view-empty">
          <div className="view-empty-icon">
            <ClipboardList size={48} strokeWidth={1.2} />
          </div>
          <h3>No tasks yet</h3>
          <p>Completed and failed tasks will appear here with full step-by-step details.</p>
        </div>
      ) : (
        <div className="task-list">
          {tasks.map((task) => (
            <TaskCard key={task.id} task={task} />
          ))}
        </div>
      )}
    </div>
  )
}
