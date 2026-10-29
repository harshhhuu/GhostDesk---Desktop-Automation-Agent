import { useEffect } from 'react'
import {
  MessageSquare,
  Eye,
  ClipboardList,
  Wrench,
  Settings,
  Ghost,
  Plus,
  LogOut,
  Trash2,
  Clock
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

  // Auth & Conversations
  const user = useAppStore((s) => s.user)
  const logout = useAppStore((s) => s.logout)
  const conversations = useAppStore((s) => s.conversations)
  const activeConversationId = useAppStore((s) => s.activeConversationId)
  const setConversations = useAppStore((s) => s.setConversations)
  const addConversation = useAppStore((s) => s.addConversation)
  const setActiveConversation = useAppStore((s) => s.setActiveConversation)
  const removeConversation = useAppStore((s) => s.removeConversation)
  const clearMessages = useAppStore((s) => s.clearMessages)
  const addMessage = useAppStore((s) => s.addMessage)

  const lastActions = actionLog.slice(-3)

  // Load conversations on mount or when user changes
  useEffect(() => {
    if (!user) return
    const loadConversations = async () => {
      try {
        const res = await fetch(`http://127.0.0.1:8765/api/conversations/${user.uid}`)
        const data = await res.json()
        if (data.conversations) {
          setConversations(data.conversations)
        }
      } catch (err) {
        console.error('Failed to load conversations:', err)
      }
    }
    loadConversations()
  }, [user, setConversations])

  const handleNewChat = async () => {
    const convId = `conv-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
    const userId = user?.uid || 'guest'
    try {
      const res = await fetch('http://127.0.0.1:8765/api/conversations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: convId, user_id: userId, title: 'New Chat' }),
      })
      const data = await res.json()
      if (data.conversation) {
        addConversation(data.conversation)
      } else {
        // Fallback local conversation
        addConversation({
          id: convId,
          user_id: userId,
          title: 'New Chat',
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString()
        })
      }
    } catch {
      addConversation({
        id: convId,
        user_id: userId,
        title: 'New Chat',
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString()
      })
    }

    setActiveConversation(convId)
    clearMessages()
    addMessage({
      id: 'welcome',
      role: 'assistant',
      content: "Hi! I'm **GhostDesk** 👻\n\nTell me what to do and I'll handle it on the ghost desktop — invisible to you, visible to me.\n\nTry something like:\n- *\"Find the cheapest laptop on Amazon under ₹50,000\"*\n- *\"Organize my Downloads folder by file type\"*\n- *\"Search for flights from Mumbai to Delhi on MakeMyTrip\"*",
      timestamp: new Date()
    })
    setActiveView('chat')
  }

  const handleSelectConversation = async (convId: string) => {
    setActiveConversation(convId)
    setActiveView('chat')
    try {
      const res = await fetch(`http://127.0.0.1:8765/api/conversations/${convId}/messages`)
      const data = await res.json()
      if (data.messages && data.messages.length > 0) {
        clearMessages()
        data.messages.forEach((msg: any) => {
          addMessage({
            id: msg.id,
            role: msg.role,
            content: msg.content,
            timestamp: new Date(msg.created_at)
          })
        })
      } else {
        clearMessages()
        addMessage({
          id: 'welcome',
          role: 'assistant',
          content: "Hi! I'm **GhostDesk** 👻\n\nTell me what to do and I'll handle it on the ghost desktop — invisible to you, visible to me.",
          timestamp: new Date()
        })
      }
    } catch (err) {
      console.error('Failed to load messages for conversation:', err)
    }
  }

  const handleDeleteConversation = async (e: React.MouseEvent, convId: string) => {
    e.stopPropagation()
    try {
      await fetch(`http://127.0.0.1:8765/api/conversations/${convId}`, { method: 'DELETE' })
    } catch (err) {
      console.error('Failed to delete conversation:', err)
    }
    removeConversation(convId)
  }

  const handleLogout = () => {
    localStorage.removeItem('ghostdesk_user')
    logout()
  }

  return (
    <aside className="sidebar">
      {/* ── 1. App Header & Logo ── */}
      <div className="sidebar-logo">
        <div className="sidebar-logo-icon">
          <Ghost size={20} strokeWidth={2.2} />
        </div>
        <span className="sidebar-logo-text">GhostDesk</span>
      </div>

      {/* ── 2. User Profile Card ── */}
      {user && (
        <div className="sidebar-user">
          {user.photoURL ? (
            <img src={user.photoURL} alt={user.displayName} className="sidebar-user-avatar" referrerPolicy="no-referrer" />
          ) : (
            <div className="sidebar-user-avatar-placeholder">
              {(user.displayName || user.email || 'G')[0].toUpperCase()}
            </div>
          )}
          <div className="sidebar-user-info">
            <span className="sidebar-user-name">{user.displayName || 'User'}</span>
            <span className="sidebar-user-email">{user.email}</span>
          </div>
          <button className="sidebar-logout-btn" onClick={handleLogout} title="Sign out">
            <LogOut size={13} />
          </button>
        </div>
      )}

      {/* ── 3. Primary Navigation (Top of Sidebar!) ── */}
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
              <Icon size={17} strokeWidth={isActive ? 2.2 : 1.6} />
              <span>{item.label}</span>
            </button>
          )
        })}
      </nav>

      <div className="sidebar-divider" />

      {/* ── 4. Recent Chats Section Header & List ── */}
      <div className="sidebar-section-header">
        <span className="sidebar-section-title">
          <Clock size={12} />
          Recent Chats
        </span>
        <button className="sidebar-quick-new-btn" onClick={handleNewChat} title="New Chat">
          <Plus size={13} />
          <span>New</span>
        </button>
      </div>

      <div className="sidebar-conversations">
        {conversations.length > 0 ? (
          conversations.map((conv) => (
            <button
              key={conv.id}
              className={`sidebar-conv-item ${activeConversationId === conv.id ? 'active' : ''}`}
              onClick={() => handleSelectConversation(conv.id)}
              title={conv.title}
            >
              <MessageSquare size={13} className="sidebar-conv-icon" />
              <span className="sidebar-conv-title">{conv.title}</span>
              <button
                className="sidebar-conv-delete"
                onClick={(e) => handleDeleteConversation(e, conv.id)}
                title="Delete chat"
              >
                <Trash2 size={11} />
              </button>
            </button>
          ))
        ) : (
          <div className="sidebar-empty-chats">
            <span>No chat history yet</span>
          </div>
        )}
      </div>

      <div className="sidebar-divider" />

      {/* ── 5. Status & Mini Action Log (Pinned to bottom) ── */}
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

      {lastActions.length > 0 && (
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
      )}
    </aside>
  )
}
