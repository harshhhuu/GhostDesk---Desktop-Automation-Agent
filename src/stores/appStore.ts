import { create } from 'zustand'
import type { ViewType, AgentStatus, ChatMessage, Task, ActionLogEntry, AuthUser, Conversation } from './types'

interface AppState {
  // Navigation
  activeView: ViewType
  setActiveView: (view: ViewType) => void

  // Agent Status
  agentStatus: AgentStatus
  currentStepDescription: string
  currentStepIndex: number
  totalSteps: number
  setAgentStatus: (status: AgentStatus) => void
  setProgress: (step: number, total: number, description: string) => void

  // Chat
  messages: ChatMessage[]
  addMessage: (message: ChatMessage) => void
  updateMessage: (id: string, updates: Partial<ChatMessage>) => void
  clearMessages: () => void

  // Tasks
  tasks: Task[]
  setTasks: (tasks: Task[]) => void
  activeTaskId: string | null
  addTask: (task: Task) => void
  updateTask: (id: string, updates: Partial<Task>) => void
  setActiveTask: (id: string | null) => void

  // Action Log
  actionLog: ActionLogEntry[]
  addLogEntry: (entry: ActionLogEntry) => void
  clearLog: () => void

  // Settings
  apiKey: string
  setApiKey: (key: string) => void

  // WebSocket
  wsSendMessage: ((type: string, payload: any) => boolean) | null
  setWsSendMessage: (fn: (type: string, payload: any) => boolean) => void

  // Task execution lock
  isTaskRunning: boolean
  setTaskRunning: (running: boolean) => void
  lastTaskStatus: Task['status'] | null
  setLastTaskStatus: (status: Task['status'] | null) => void

  // Live View
  latestScreenshot: string | null
  setLatestScreenshot: (screenshot: string | null) => void

  // Thinking state (Antigravity-style live processing)
  isThinking: boolean
  thinkingStage: string
  thinkingText: string
  setThinking: (thinking: boolean, stage?: string, text?: string) => void

  // Auth
  user: AuthUser | null
  isAuthenticated: boolean
  setUser: (user: AuthUser | null) => void
  logout: () => void

  // Conversations
  conversations: Conversation[]
  activeConversationId: string | null
  setConversations: (conversations: Conversation[]) => void
  addConversation: (conversation: Conversation) => void
  setActiveConversation: (id: string | null) => void
  removeConversation: (id: string) => void
  updateConversationTitle: (id: string, title: string) => void
}

export const useAppStore = create<AppState>((set) => ({
  // Navigation
  activeView: 'chat',
  setActiveView: (view) => set({ activeView: view }),

  // Agent Status
  agentStatus: 'idle',
  currentStepDescription: '',
  currentStepIndex: 0,
  totalSteps: 0,
  setAgentStatus: (status) => set({ agentStatus: status }),
  setProgress: (step, total, description) => set({
    currentStepIndex: step,
    totalSteps: total,
    currentStepDescription: description
  }),

  // Chat
  messages: [
    {
      id: 'welcome',
      role: 'assistant',
      content: "Hi! I'm **GhostDesk** 👻\n\nTell me what to do and I'll handle it on the ghost desktop — invisible to you, visible to me.\n\nTry something like:\n- *\"Find the cheapest laptop on Amazon under ₹50,000\"*\n- *\"Organize my Downloads folder by file type\"*\n- *\"Search for flights from Mumbai to Delhi on MakeMyTrip\"*",
      timestamp: new Date()
    }
  ],
  addMessage: (message) =>
    set((state) => ({ messages: [...state.messages, message] })),
  updateMessage: (id, updates) =>
    set((state) => ({
      messages: state.messages.map((m) =>
        m.id === id ? { ...m, ...updates } : m
      )
    })),
  clearMessages: () =>
    set({ messages: [] }),

  // Tasks
  tasks: [],
  setTasks: (tasks) => set({ tasks }),
  activeTaskId: null,
  addTask: (task) =>
    set((state) => ({ tasks: [task, ...state.tasks] })),
  updateTask: (id, updates) =>
    set((state) => ({
      tasks: state.tasks.map((t) =>
        t.id === id ? { ...t, ...updates } : t
      )
    })),
  setActiveTask: (id) => set({ activeTaskId: id }),

  // Action Log
  actionLog: [],
  addLogEntry: (entry) =>
    set((state) => ({ actionLog: [...state.actionLog, entry] })),
  clearLog: () => set({ actionLog: [] }),

  // Settings
  apiKey: '',
  setApiKey: (key) => set({ apiKey: key }),

  // WebSocket
  wsSendMessage: null,
  setWsSendMessage: (fn) => set({ wsSendMessage: fn }),

  // Task execution lock
  isTaskRunning: false,
  setTaskRunning: (running) => set({ isTaskRunning: running }),
  lastTaskStatus: null,
  setLastTaskStatus: (status) => set({ lastTaskStatus: status }),

  // Live View
  latestScreenshot: null,
  setLatestScreenshot: (screenshot) => set({ latestScreenshot: screenshot }),

  // Thinking state
  isThinking: false,
  thinkingStage: '',
  thinkingText: '',
  setThinking: (thinking, stage = '', text = '') => set({
    isThinking: thinking,
    thinkingStage: stage,
    thinkingText: text
  }),

  // Auth
  user: null,
  isAuthenticated: false,
  setUser: (user) => set({ user, isAuthenticated: !!user }),
  logout: () => set({
    user: null,
    isAuthenticated: false,
    conversations: [],
    activeConversationId: null,
    messages: []
  }),

  // Conversations
  conversations: [],
  activeConversationId: null,
  setConversations: (conversations) => set({ conversations }),
  addConversation: (conversation) => set((state) => ({
    conversations: [conversation, ...state.conversations]
  })),
  setActiveConversation: (id) => set({ activeConversationId: id }),
  removeConversation: (id) => set((state) => ({
    conversations: state.conversations.filter(c => c.id !== id),
    ...(state.activeConversationId === id ? { activeConversationId: null, messages: [] } : {})
  })),
  updateConversationTitle: (id, title) => set((state) => ({
    conversations: state.conversations.map(c => c.id === id ? { ...c, title } : c)
  })),
}))
