import { useEffect } from 'react'
import { useAppStore } from './stores/appStore'
import { useWebSocket } from './hooks/useWebSocket'
import Sidebar from './components/Sidebar/Sidebar'
import ChatView from './components/Chat/ChatView'
import LiveView from './components/LiveView/LiveView'
import TaskHistory from './components/Tasks/TaskHistory'
import ToolsManager from './components/Tools/ToolsManager'
import SettingsView from './components/Settings/Settings'
import AuthScreen from './components/Auth/AuthScreen'
import DesktopNotch from './components/Notch/DesktopNotch'

function MainApp() {
  const activeView = useAppStore((s) => s.activeView)
  const isAuthenticated = useAppStore((s) => s.isAuthenticated)
  const setUser = useAppStore((s) => s.setUser)
  
  // Initialize WebSocket connection for main window
  useWebSocket()

  // Auto-restore user session from localStorage
  useEffect(() => {
    const saved = localStorage.getItem('ghostdesk_user')
    if (saved) {
      try {
        const user = JSON.parse(saved)
        setUser(user)
      } catch (e) {
        localStorage.removeItem('ghostdesk_user')
      }
    }
  }, [setUser])

  // Show auth screen if not logged in
  if (!isAuthenticated) {
    return (
      <>
        <div className="titlebar">
          <span className="titlebar-title">GhostDesk</span>
        </div>
        <AuthScreen />
      </>
    )
  }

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

function App() {
  const isNotchView = typeof window !== 'undefined' && (
    window.location.search.includes('view=notch') ||
    window.location.hash.includes('notch')
  )

  // Floating Desktop Notch Window (Wispr Flow style)
  if (isNotchView) {
    return <DesktopNotch />
  }

  return <MainApp />
}

export default App
