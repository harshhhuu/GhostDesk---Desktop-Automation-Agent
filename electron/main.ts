import { app, BrowserWindow, ipcMain, globalShortcut, screen } from 'electron'
import { join } from 'path'
import { existsSync } from 'fs'
import { PythonBridge } from './python-bridge'

let mainWindow: BrowserWindow | null = null
let notchWindow: BrowserWindow | null = null

function getPreloadPath(): string {
  const candidates = [
    join(__dirname, '../preload/preload.js'),
    join(__dirname, '../preload/index.js'),
    join(__dirname, '../../preload/preload.js'),
    join(__dirname, '../../preload/index.js')
  ]
  for (const c of candidates) {
    if (existsSync(c)) return c
  }
  return join(__dirname, '../preload/preload.js')
}

function createWindow(): void {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 900,
    minHeight: 600,
    frame: false,
    titleBarStyle: 'hidden',
    titleBarOverlay: {
      color: '#F0F2F8',
      symbolColor: '#2D3142',
      height: 36
    },
    backgroundColor: '#FAFBFE',
    webPreferences: {
      preload: getPreloadPath(),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false
    },
    icon: join(__dirname, '../../assets/icon.png'),
    show: false
  })

  // Graceful show
  mainWindow.on('ready-to-show', () => {
    mainWindow?.show()
  })

  // Load the renderer
  if (process.env.ELECTRON_RENDERER_URL) {
    mainWindow.loadURL(process.env.ELECTRON_RENDERER_URL)
  } else {
    mainWindow.loadFile(join(__dirname, '../renderer/index.html'))
  }

  // Open devtools in development (detached so it doesn't mess with layout)
  if (process.env.NODE_ENV === 'development') {
    // mainWindow.webContents.openDevTools({ mode: 'detach' })
  }

  mainWindow.on('closed', () => {
    mainWindow = null
  })
}

// ── Wispr Flow-style System Desktop Notch Window ──
function createNotchWindow(): void {
  const primaryDisplay = screen.getPrimaryDisplay()
  const screenWidth = primaryDisplay.bounds.width

  // Ultra-compact, sleek micro-capsule
  const initialWidth = 72
  const initialHeight = 26
  const x = Math.round((screenWidth - initialWidth) / 2)
  const y = 0

  notchWindow = new BrowserWindow({
    width: initialWidth,
    height: initialHeight,
    x: x,
    y: y,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: true,
    hasShadow: false,
    backgroundColor: '#00000000',
    focusable: true,
    webPreferences: {
      preload: getPreloadPath(),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false
    },
    show: false
  })

  // Float above Windows apps on top of desktop screen
  notchWindow.setAlwaysOnTop(true, 'status')
  notchWindow.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true })

  notchWindow.on('ready-to-show', () => {
    notchWindow?.showInactive() // Show without stealing focus
  })

  // Load the renderer with ?view=notch
  if (process.env.ELECTRON_RENDERER_URL) {
    notchWindow.loadURL(`${process.env.ELECTRON_RENDERER_URL}?view=notch`)
  } else {
    notchWindow.loadFile(join(__dirname, '../renderer/index.html'), {
      query: { view: 'notch' }
    })
  }

  notchWindow.on('closed', () => {
    notchWindow = null
  })
}

const pythonBridge = new PythonBridge()

// IPC Handlers
ipcMain.handle('window:minimize', () => mainWindow?.minimize())
ipcMain.handle('window:maximize', () => {
  if (mainWindow?.isMaximized()) {
    mainWindow.unmaximize()
  } else {
    mainWindow?.maximize()
  }
})
ipcMain.handle('window:close', () => mainWindow?.close())

// Backend send message bridge
ipcMain.handle('backend:send', async (_, message: unknown) => {
  return { status: 'success', received: message }
})

// Bring main GhostDesk window to front
ipcMain.handle('window:show-main', () => {
  if (mainWindow && !mainWindow.isDestroyed()) {
    if (mainWindow.isMinimized()) mainWindow.restore()
    mainWindow.show()
    mainWindow.focus()
  } else {
    createWindow()
  }
})

// Dynamically resize desktop notch bounds (smoothly expands on screen)
ipcMain.handle('notch:resize', (_, { width, height }: { width: number; height: number }) => {
  if (!notchWindow || notchWindow.isDestroyed()) return
  const primaryDisplay = screen.getPrimaryDisplay()
  const screenWidth = primaryDisplay.bounds.width
  const w = Math.max(Math.round(width), 60)
  const h = Math.max(Math.round(height), 22)
  const x = Math.round((screenWidth - w) / 2)
  const y = 0
  notchWindow.setBounds({ x, y, width: w, height: h })
})

// API Settings persistence IPC handlers
ipcMain.handle('settings:save', async (_, apiKey: string) => {
  try {
    const res = await fetch('http://127.0.0.1:8765/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ apiKey })
    })
    return await res.json()
  } catch (err) {
    console.error('Failed to save settings to Python backend:', err)
    return { status: 'error', error: String(err) }
  }
})

ipcMain.handle('settings:load', async () => {
  try {
    const res = await fetch('http://127.0.0.1:8765/api/settings')
    return await res.json()
  } catch (err) {
    console.error('Failed to load settings from Python backend:', err)
    return { apiKey: '' }
  }
})

app.whenReady().then(() => {
  // Start Python subprocess
  pythonBridge.start()
  
  createWindow()
  createNotchWindow()

  // Register global hotkey — brings GhostDesk up and focuses the input bar
  globalShortcut.register('CommandOrControl+Shift+G', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore()
      mainWindow.show()
      mainWindow.focus()
      // Tell the renderer to auto-focus the input bar for instant typing
      mainWindow.webContents.send('focus-input')
    }
  })

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
      createNotchWindow()
    }
  })
})

app.on('window-all-closed', () => {
  globalShortcut.unregisterAll()
  
  // Stop Python subprocess on exit
  pythonBridge.stop()
  
  if (process.platform !== 'darwin') {
    app.quit()
  }
})
