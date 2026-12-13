import { app, BrowserWindow, ipcMain, globalShortcut, screen, session } from 'electron'
import { randomBytes } from 'crypto'
import { join } from 'path'
import { existsSync } from 'fs'
import { startGoogleLogin, cancelGoogleLogin } from './google-login'
import { PythonBridge } from './python-bridge'

let mainWindow: BrowserWindow | null = null
let notchWindow: BrowserWindow | null = null
let notchResizeTimer: NodeJS.Timeout | null = null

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
  const initialWidth = 90
  const initialHeight = 28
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

const sessionToken = randomBytes(32).toString('hex')
const backendHeaders = { 'x-ghostdesk-session': sessionToken }
const pythonBridge = new PythonBridge()

// IPC Handlers
ipcMain.handle('auth:google', (event) => {
  if (!mainWindow || event.senderFrame !== mainWindow.webContents.mainFrame) throw new Error('Sign-in unavailable.')
  return startGoogleLogin()
})
ipcMain.handle('auth:cancel', (event) => {
  if (mainWindow && event.senderFrame === mainWindow.webContents.mainFrame) cancelGoogleLogin()
})
app.on('before-quit', cancelGoogleLogin)

ipcMain.handle('window:minimize', () => mainWindow?.minimize())
ipcMain.handle('window:maximize', () => {
  if (mainWindow?.isMaximized()) {
    mainWindow.unmaximize()
  } else {
    mainWindow?.maximize()
  }
})
ipcMain.handle('window:close', () => mainWindow?.close())
ipcMain.handle('app:quit', () => {
  app.quit()
  return { status: 'quitting' }
})

// Backend send message bridge
ipcMain.handle('backend:send', async (_, message: unknown) => {
  try {
    const res = await fetch('http://127.0.0.1:8765/api/command', {
      method: 'POST', headers: { ...backendHeaders, 'Content-Type': 'application/json' }, body: JSON.stringify(message)
    })
    const body = await res.json()
    if (!res.ok) throw new Error(body.detail || `Backend returned HTTP ${res.status}`)
    return body
  } catch (err) {
    return { status: 'error', error: String(err) }
  }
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
  const bounds = primaryDisplay.bounds
  const w = Math.min(Math.max(Math.round(width), 60), Math.min(520, bounds.width))
  const h = Math.min(Math.max(Math.round(height), 22), 360)
  const target = { x: Math.round(bounds.x + (bounds.width - w) / 2), y: bounds.y, width: w, height: h }
  if (notchResizeTimer) clearInterval(notchResizeTimer)

  const start = notchWindow.getBounds()
  const startedAt = Date.now()
  const duration = 220
  notchResizeTimer = setInterval(() => {
    if (!notchWindow || notchWindow.isDestroyed()) {
      if (notchResizeTimer) clearInterval(notchResizeTimer)
      notchResizeTimer = null
      return
    }
    const progress = Math.min((Date.now() - startedAt) / duration, 1)
    const eased = 1 - Math.pow(1 - progress, 3)
    notchWindow.setBounds({
      x: Math.round(start.x + (target.x - start.x) * eased),
      y: Math.round(start.y + (target.y - start.y) * eased),
      width: Math.round(start.width + (target.width - start.width) * eased),
      height: Math.round(start.height + (target.height - start.height) * eased),
    })
    if (progress >= 1 && notchResizeTimer) {
      clearInterval(notchResizeTimer)
      notchResizeTimer = null
      notchWindow?.setBounds(target)
    }
  }, 16)
})

// API Settings persistence IPC handlers
ipcMain.handle('settings:save', async (_, settings: { apiKey: string; model?: string; confirm_delete?: string; no_auto_password?: string; ask_before_email?: string; browser_session_mode?: string; fallback?: string }) => {
  try {
    const res = await fetch('http://127.0.0.1:8765/api/settings/all', {
      method: 'POST',
      headers: { ...backendHeaders, 'Content-Type': 'application/json' },
      body: JSON.stringify(settings)
    })
    const body = await res.json()
    if (!res.ok) throw new Error(body.detail || `Backend returned HTTP ${res.status}`)
    return body
  } catch (err) {
    console.error('Failed to save settings to Python backend:', err)
    return { status: 'error', error: String(err) }
  }
})

ipcMain.handle('settings:load', async () => {
  try {
    const res = await fetch('http://127.0.0.1:8765/api/settings', { headers: backendHeaders })
    if (!res.ok) throw new Error(`Backend returned HTTP ${res.status}`)
    return await res.json()
  } catch (err) {
    console.error('Failed to load settings from Python backend:', err)
    return { apiKey: '' }
  }
})

app.whenReady().then(() => {
  // Start Python subprocess
  if (!app.requestSingleInstanceLock()) {
    app.quit()
    return
  }
  app.on('second-instance', () => {
    mainWindow?.restore()
    mainWindow?.show()
    mainWindow?.focus()
  })
  session.defaultSession.webRequest.onBeforeSendHeaders(
    { urls: ['http://127.0.0.1:8765/*', 'ws://127.0.0.1:8765/*'] },
    (details, callback) => {
      if (details.webContentsId === mainWindow?.webContents.id || details.webContentsId === notchWindow?.webContents.id) {
        Object.assign(details.requestHeaders, backendHeaders)
      }
      callback({ requestHeaders: details.requestHeaders })
    }
  )
  app.on('web-contents-created', (_, contents) => {
    contents.on('will-navigate', event => {
      if (contents === mainWindow?.webContents || contents === notchWindow?.webContents) event.preventDefault()
    })
    contents.setWindowOpenHandler(({ url }) => ({
      action: url === 'about:blank' || url.startsWith('https://ghostdesk-f1d97.firebaseapp.com/__/auth/') ? 'allow' : 'deny',
      overrideBrowserWindowOptions: { webPreferences: { nodeIntegration: false, contextIsolation: true, sandbox: true } }
    }))
  })
  pythonBridge.start(sessionToken)
  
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

app.on('will-quit', () => pythonBridge.stop())
