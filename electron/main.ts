import { app, BrowserWindow, ipcMain, globalShortcut, Tray, Menu, nativeImage } from 'electron'
import { join } from 'path'

let mainWindow: BrowserWindow | null = null
let tray: Tray | null = null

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
      preload: join(__dirname, '../preload/index.js'),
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

  // Open devtools in development
  if (process.env.NODE_ENV === 'development') {
    mainWindow.webContents.openDevTools({ mode: 'detach' })
  }
}

import { PythonBridge } from './python-bridge'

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

