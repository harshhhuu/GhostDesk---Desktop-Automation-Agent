import { contextBridge, ipcRenderer } from 'electron'

// Expose protected APIs to the renderer process
contextBridge.exposeInMainWorld('electronAPI', {
  googleLogin: (): Promise<string> => ipcRenderer.invoke('auth:google'),
  cancelGoogleLogin: () => ipcRenderer.invoke('auth:cancel'),
  // Window controls
  minimize: () => ipcRenderer.invoke('window:minimize'),
  maximize: () => ipcRenderer.invoke('window:maximize'),
  close: () => ipcRenderer.invoke('window:close'),
  quitApp: () => ipcRenderer.invoke('app:quit'),

  // Python backend bridge
  sendToBackend: (message: unknown) => ipcRenderer.invoke('backend:send', message),
  onBackendMessage: (callback: (data: unknown) => void) => {
    const handler = (_event: any, data: unknown) => callback(data)
    ipcRenderer.on('backend:message', handler)
    return () => ipcRenderer.removeListener('backend:message', handler)
  },

  // Status updates
  onStatusUpdate: (callback: (status: string) => void) => {
    const handler = (_event: any, status: string) => callback(status)
    ipcRenderer.on('status:update', handler)
    return () => ipcRenderer.removeListener('status:update', handler)
  },

  // Settings operations
  saveSettings: (settings: { apiKey: string; model?: string; confirm_delete?: string; no_auto_password?: string; ask_before_email?: string; browser_session_mode?: string; fallback?: string }) => ipcRenderer.invoke('settings:save', settings),
  loadSettings: () => ipcRenderer.invoke('settings:load'),

  // Focus input bar (triggered by global hotkey Ctrl+Shift+G)
  onFocusInput: (callback: () => void) => {
    const handler = () => callback()
    ipcRenderer.on('focus-input', handler)
    return () => ipcRenderer.removeListener('focus-input', handler)
  },

  // Wispr Flow-style Desktop Notch controls
  resizeNotch: (bounds: { width: number; height: number }) => ipcRenderer.invoke('notch:resize', bounds),
  showMainWindow: () => ipcRenderer.invoke('window:show-main')
})
