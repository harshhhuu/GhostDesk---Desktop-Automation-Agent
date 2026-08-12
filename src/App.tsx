import { useAppStore } from './stores/appStore'
import { useWebSocket } from './hooks/useWebSocket'
import Sidebar from './components/Sidebar/Sidebar'
import ChatView from './components/Chat/ChatView'
import LiveView from './components/LiveView/LiveView'
import TaskHistory from './components/Tasks/TaskHistory'
import ToolsManager from './components/Tools/ToolsManager'
import SettingsView from './components/Settings/Settings'

function App() {
  const activeView = useAppStore((s) => s.activeView)
  
  // Initialize WebSocket connection
  useWebSocket()

  return (
    <>
      {/* Titlebar (drag region for frameless window) */}
      <div className="titlebar">
        <span className="titlebar-title">GhostDesk</span>
      </div>

      {/* Main Layout */}
      <div className="app-layout">
        <Sidebar />
        <main className="main-content" key={activeView}>
          {activeView === 'chat' && <ChatView />}
          {activeView === 'liveview' && <LiveView />}
          {activeView === 'tasks' && <TaskHistory />}
          {activeView === 'tools' && <ToolsManager />}
          {activeView === 'settings' && <SettingsView />}
        </main>
      </div>
    </>
  )
}

export default App
