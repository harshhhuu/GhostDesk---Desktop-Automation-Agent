import { contextBridge, ipcRenderer } from 'electron'

// Expose protected APIs to the renderer process
contextBridge.exposeInMainWorld('electronAPI', {
  // Window controls
  minimize: () => ipcRenderer.invoke('window:minimize'),
  maximize: () => ipcRenderer.invoke('window:maximize'),
  close: () => ipcRenderer.invoke('window:close'),

  // Python backend bridge (will be implemented in Phase 1 Week 2)
  sendToBackend: (message: unknown) => ipcRenderer.invoke('backend:send', message),
  onBackendMessage: (callback: (data: unknown) => void) => {
    ipcRenderer.on('backend:message', (_event, data) => callback(data))
    return () => ipcRenderer.removeAllListeners('backend:message')
  },

  // Status updates
  onStatusUpdate: (callback: (status: string) => void) => {
    ipcRenderer.on('status:update', (_event, status) => callback(status))
    return () => ipcRenderer.removeAllListeners('status:update')
  },

  // Settings operations
  saveSettings: (apiKey: string) => ipcRenderer.invoke('settings:save', apiKey),
  loadSettings: () => ipcRenderer.invoke('settings:load'),

  // Focus input bar (triggered by global hotkey Ctrl+Shift+G)
  onFocusInput: (callback: () => void) => {
    ipcRenderer.on('focus-input', () => callback())
    return () => ipcRenderer.removeAllListeners('focus-input')
  }
})

