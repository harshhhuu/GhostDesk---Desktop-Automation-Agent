import { spawn, ChildProcess } from 'child_process'
import { join } from 'path'
import { existsSync } from 'fs'
import { app } from 'electron'

export class PythonBridge {
  private pythonProcess: ChildProcess | null = null

  constructor() {}

  public start(): void {
    if (this.pythonProcess) {
      console.log('Python backend is already running.')
      return
    }

    let pythonCmd = process.platform === 'win32' ? 'python' : 'python3'
    
    // Robust search for backend/main.py across development and production
    const possiblePaths = [
      join(process.cwd(), 'backend', 'main.py'),
      join(app.getAppPath(), 'backend', 'main.py'),
      join(__dirname, '../../backend/main.py'),
      join(__dirname, '../backend/main.py'),
      join(process.resourcesPath, 'backend', 'main.py')
    ]
    const scriptPath = possiblePaths.find(p => existsSync(p)) || possiblePaths[0]

    console.log(`Spawning Python process: ${pythonCmd} ${scriptPath}`)

    // Spawn Python process
    this.pythonProcess = spawn(pythonCmd, [scriptPath], {
      env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONUTF8: '1' },
      stdio: 'pipe'
    })

    const attachHandlers = (proc: ChildProcess) => {
      proc.stdout?.on('data', (data) => {
        console.log(`[Python Stdout]: ${data.toString().trim()}`)
      })

      proc.stderr?.on('data', (data) => {
        console.error(`[Python Stderr]: ${data.toString().trim()}`)
      })

      proc.on('close', (code) => {
        console.log(`Python process exited with code ${code}`)
        if (this.pythonProcess === proc) {
          this.pythonProcess = null
        }
      })
    }

    attachHandlers(this.pythonProcess)

    this.pythonProcess.on('error', (err) => {
      console.error(`Failed to start Python process: ${err.message}`)
      
      // Retry with python3 if python failed (common on macOS/Linux)
      if (pythonCmd === 'python') {
        console.log('Retrying with python3...')
        pythonCmd = 'python3'
        const retryProc = spawn(pythonCmd, [scriptPath], {
          env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONUTF8: '1' },
          stdio: 'pipe'
        })
        this.pythonProcess = retryProc
        attachHandlers(retryProc)
        retryProc.on('error', (retryErr) => {
          console.error(`Failed to start Python process (retry): ${retryErr.message}`)
          if (this.pythonProcess === retryProc) {
            this.pythonProcess = null
          }
        })
      } else {
        this.pythonProcess = null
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
