import { spawn, ChildProcess } from 'child_process'
import { join } from 'path'
import { app } from 'electron'

export class PythonBridge {
  private pythonProcess: ChildProcess | null = null

  constructor() {}

  public start(): void {
    if (this.pythonProcess) {
      console.log('Python backend is already running.')
      return
    }

    const isDev = !app.isPackaged
    let pythonCmd = process.platform === 'win32' ? 'python' : 'python3'
    let scriptPath = ''

    if (isDev) {
      // In development, resolve backend/main.py from workspace root
      scriptPath = join(app.getAppPath(), 'backend/main.py')
    } else {
      // In production, we'd bundle it or run embedded python (configured in Phase 5)
      // For now fallback to packaged dir path
      scriptPath = join(process.resourcesPath, 'backend/main.py')
    }

    console.log(`Spawning Python process: ${pythonCmd} ${scriptPath}`)

    // Spawn Python process
    this.pythonProcess = spawn(pythonCmd, [scriptPath], {
      env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONUTF8: '1' },
      stdio: 'pipe'
    })

    // Capture stdout
    this.pythonProcess.stdout?.on('data', (data) => {
      console.log(`[Python Stdout]: ${data.toString().trim()}`)
    })

    // Capture stderr
    this.pythonProcess.stderr?.on('data', (data) => {
      console.error(`[Python Stderr]: ${data.toString().trim()}`)
    })

    // Handle process exits
    this.pythonProcess.on('close', (code) => {
      console.log(`Python process exited with code ${code}`)
      this.pythonProcess = null
    })

    this.pythonProcess.on('error', (err) => {
      console.error(`Failed to start Python process: ${err.message}`)
      
      // Retry with python3 if python failed (common on macOS/Linux)
      if (pythonCmd === 'python') {
        console.log('Retrying with python3...')
        pythonCmd = 'python3'
        this.pythonProcess = spawn(pythonCmd, [scriptPath], {
          env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONUTF8: '1' },
          stdio: 'pipe'
        })
        // Re-wire all event handlers
        this.pythonProcess.stdout?.on('data', (data) => console.log(`[Python Stdout]: ${data.toString().trim()}`))
        this.pythonProcess.stderr?.on('data', (data) => console.error(`[Python Stderr]: ${data.toString().trim()}`))
        this.pythonProcess.on('close', (code) => {
          console.log(`Python process exited with code ${code}`)
          this.pythonProcess = null
        })
        this.pythonProcess.on('error', (retryErr) => {
          console.error(`Failed to start Python process (retry): ${retryErr.message}`)
          this.pythonProcess = null
        })
      }
    })
  }

  public stop(): void {
    if (this.pythonProcess) {
      console.log('Terminating Python process...')
      this.pythonProcess.kill()
      this.pythonProcess = null
    }
  }
}
