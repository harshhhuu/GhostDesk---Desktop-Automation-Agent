interface ElectronAPI {
  minimize: () => Promise<void>
  maximize: () => Promise<void>
  close: () => Promise<void>
  sendToBackend: (message: unknown) => Promise<void>
  onBackendMessage: (callback: (data: any) => void) => () => void
  onStatusUpdate: (callback: (status: string) => void) => () => void
  saveSettings: (apiKey: string) => Promise<{ status: string; error?: string }>
  loadSettings: () => Promise<{ apiKey: string }>
  onFocusInput?: (callback: () => void) => () => void
  resizeNotch?: (bounds: { width: number; height: number }) => Promise<void>
  showMainWindow?: () => Promise<void>
}

interface Window {
  electronAPI?: ElectronAPI
}
