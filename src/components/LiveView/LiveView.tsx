import { Eye, MonitorPlay } from 'lucide-react'
import './LiveView.css'

export default function LiveView() {
  return (
    <div className="view-container">
      <div className="view-header">
        <Eye size={20} />
        <h2>Live View — Ghost Desktop</h2>
      </div>
      <div className="view-empty">
        <div className="view-empty-icon">
          <MonitorPlay size={48} strokeWidth={1.2} />
        </div>
        <h3>No active task</h3>
        <p>Start a task from the Chat view to see live screenshots of the ghost desktop here.</p>
      </div>
    </div>
  )
}
