// Type definitions for GhostDesk

export type ViewType = 'chat' | 'liveview' | 'tasks' | 'tools' | 'settings'

export type AgentStatus = 'idle' | 'working' | 'error' | 'offline'

export type MessageRole = 'user' | 'assistant' | 'system'

export interface PlanStep {
  step: number
  tool: string
  args: Record<string, unknown>
  description: string
  status: 'pending' | 'running' | 'completed' | 'failed' | 'blocked'
}

export interface TaskPlan {
  task: string
  steps: PlanStep[]
  reasoning?: string
}

export interface ChatMessage {
  id: string
  role: MessageRole
  content: string
  timestamp: Date
  plan?: TaskPlan
  screenshot?: string  // base64
  reasoning?: string
}

export interface Task {
  id: string
  command: string
  plan?: TaskPlan
  status: 'planning' | 'running' | 'completed' | 'failed' | 'cancelled' | 'partial' | 'needs_confirmation'
  stepsTotal: number
  stepsCompleted: number
  result?: string
  error?: string
  startedAt: Date
  completedAt?: Date
}

export interface ActionLogEntry {
  id: string
  taskId?: string
  level: 'info' | 'action' | 'error' | 'success'
  message: string
  timestamp: Date
}

export interface MCPServer {
  id: string
  name: string
  command: string
  args: string[]
  enabled: boolean
  description?: string
  builtIn?: boolean
}

// Auth & Conversation types

export interface AuthUser {
  uid: string
  email: string
  displayName: string
  photoURL: string
}

export interface Conversation {
  id: string
  user_id: string
  title: string
  created_at: string
  updated_at: string
}
