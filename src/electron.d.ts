interface ElectronAPI {
  googleLogin: () => Promise<string>
  cancelGoogleLogin: () => Promise<void>
  minimize: () => Promise<void>
  maximize: () => Promise<void>
  close: () => Promise<void>
  quitApp?: () => Promise<{ status: string }>
  sendToBackend: (message: unknown) => Promise<{ status: string; error?: string }>
  onBackendMessage: (callback: (data: any) => void) => () => void
  onStatusUpdate: (callback: (status: string) => void) => () => void
  saveSettings: (settings: { apiKey: string; model?: string; confirm_delete?: string; no_auto_password?: string; ask_before_email?: string; browser_session_mode?: string; fallback?: string }) => Promise<{ status: string; error?: string }>
  loadSettings: () => Promise<{ apiKey: string }>
  onFocusInput?: (callback: () => void) => () => void
  resizeNotch?: (bounds: { width: number; height: number }) => Promise<void>
  showMainWindow?: () => Promise<void>
}

interface Window {
  electronAPI?: ElectronAPI
}
