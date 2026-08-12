import { Wrench, Puzzle } from 'lucide-react'
import '../LiveView/LiveView.css'

export default function ToolsManager() {
  return (
    <div className="view-container">
      <div className="view-header">
        <Wrench size={20} />
        <h2>MCP Tool Servers</h2>
      </div>
      <div className="view-empty">
        <div className="view-empty-icon">
          <Puzzle size={48} strokeWidth={1.2} />
        </div>
        <h3>No tool servers connected</h3>
        <p>Connect MCP servers to extend GhostDesk's capabilities — file management, web search, email, and more.</p>
      </div>
    </div>
  )
}
