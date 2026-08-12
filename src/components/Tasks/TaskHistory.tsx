import { ClipboardList, ListChecks } from 'lucide-react'
import '../LiveView/LiveView.css'

export default function TaskHistory() {
  return (
    <div className="view-container">
      <div className="view-header">
        <ClipboardList size={20} />
        <h2>Task History</h2>
      </div>
      <div className="view-empty">
        <div className="view-empty-icon">
          <ListChecks size={48} strokeWidth={1.2} />
        </div>
        <h3>No tasks yet</h3>
        <p>Completed and failed tasks will appear here with full step-by-step replay and screenshots.</p>
      </div>
    </div>
  )
}
