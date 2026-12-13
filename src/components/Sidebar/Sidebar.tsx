import { useEffect, useRef, useState } from 'react'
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

  const [query, setQuery] = useState('')
  const [chatError, setChatError] = useState('')
  const searchRef = useRef<HTMLInputElement>(null)
  const visibleChats = conversations.filter(chat => chat.title.toLowerCase().includes(query.trim().toLowerCase()))
  useEffect(() => {
    const focusSearch = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        searchRef.current?.focus()
        searchRef.current?.select()
      }
    }
    window.addEventListener('keydown', focusSearch)
    return () => window.removeEventListener('keydown', focusSearch)
  }, [])

  const lastActions = actionLog.slice(-3)

  const backendOnline = agentStatus !== 'offline'
  // Reload saved chats when the backend finishes starting.
  useEffect(() => {
    if (!user || !backendOnline) return
    let cancelled = false
    const loadConversations = async () => {
      try {
        const res = await fetch(`http://127.0.0.1:8765/api/conversations/${user.uid}`)
        const data = await res.json()
        if (!cancelled && data.conversations) {
          setConversations(data.conversations)
        }
      } catch (err) {
        console.error('Failed to load conversations:', err)
      }
    }
    loadConversations()
    return () => { cancelled = true }
  }, [user, backendOnline, setConversations])

  const handleNewChat = async () => {
    const convId = `conv-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
    const userId = user?.uid || 'guest'
    const now = new Date().toISOString()
    const conversation = { id: convId, user_id: userId, title: 'New Chat', created_at: now, updated_at: now }
    addConversation(conversation)
    setActiveConversation(convId)
    clearMessages()
    setChatError('')
    setQuery('')
    setActiveView('chat')
    try {
      const response = await fetch('http://127.0.0.1:8765/api/conversations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(conversation),
      })
      if (!response.ok) throw new Error('Could not save chat')
    } catch {
      if (useAppStore.getState().activeConversationId === convId) setChatError('Chat will be saved when your first message reaches GhostDesk.')
    }
  }

  const handleSelectConversation = async (convId: string) => {
    setChatError('')
    clearMessages()
    setActiveConversation(convId)
    setActiveView('chat')
    try {
      const res = await fetch(`http://127.0.0.1:8765/api/conversations/${convId}/messages`)
      const data = await res.json()
      if (useAppStore.getState().activeConversationId !== convId) return
      if (!res.ok) throw new Error('Chat could not be loaded.')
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
      if (useAppStore.getState().activeConversationId === convId) setChatError('Could not load this chat. Select it to retry.')
      console.error('Failed to load messages for conversation:', err)
    }
  }

  const handleDeleteConversation = async (e: React.MouseEvent, convId: string) => {
    e.stopPropagation()
    try {
      const res = await fetch(`http://127.0.0.1:8765/api/conversations/${convId}`, { method: 'DELETE' })
      if (!res.ok) throw new Error('Delete failed')
      removeConversation(convId)
      setChatError('')
    } catch (err) {
      setChatError('Could not delete this chat. Try again.')
    }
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

      <input className="sidebar-search" ref={searchRef} type="search" value={query}
        onChange={event => setQuery(event.target.value)} aria-label="Search chat titles"
        placeholder="Find a chat   Ctrl K" />
      {chatError && <span role="alert" className="sidebar-empty-chats">{chatError}</span>}
      <div className="sidebar-conversations">
        {visibleChats.length > 0 ? (
          visibleChats.map((conv) => (
            <div
              key={conv.id}
              className={`sidebar-conv-item ${activeConversationId === conv.id ? 'active' : ''}`}
            >
              <button className="sidebar-select-chat" onClick={() => handleSelectConversation(conv.id)} title={conv.title}>
              <MessageSquare size={13} className="sidebar-conv-icon" />
              <span className="sidebar-conv-title">{conv.title}</span>
              </button>
              <button
                className="sidebar-conv-delete"
                onClick={(e) => handleDeleteConversation(e, conv.id)}
                title="Delete chat"
              >
                <Trash2 size={11} />
              </button>
            </div>
          ))
        ) : (
          <div className="sidebar-empty-chats">
            <span>{query ? 'No matching chats' : 'No chat history yet'}</span>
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
