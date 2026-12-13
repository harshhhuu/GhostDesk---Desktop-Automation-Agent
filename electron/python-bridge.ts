import { spawn, type ChildProcess } from 'child_process'
import { join } from 'path'
import { app } from 'electron'

export class PythonBridge {
  private child: ChildProcess | null = null

  start(token: string): void {
    if (this.child) return
    const packaged = app.isPackaged
    const command = packaged ? join(process.resourcesPath, 'service', 'ghostdesk-service.exe')
      : process.platform === 'win32' ? 'python' : 'python3'
    const args = packaged ? [] : [join(app.getAppPath(), 'backend', 'main.py')]
    const child = spawn(command, args, {
      cwd: packaged ? app.getPath('userData') : app.getAppPath(),
      windowsHide: true,
      env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONUTF8: '1', GHOSTDESK_SESSION: token },
      stdio: ['ignore', 'pipe', 'pipe']
    })
    this.child = child
    child.stdout?.on('data', data => console.log(String(data).trim()))
    child.stderr?.on('data', data => console.error(String(data).trim()))
    child.on('error', error => console.error('Backend launch failed', error.message))
    child.on('close', () => { if (this.child === child) this.child = null })
  }

  stop(): void {
    this.child?.kill()
    this.child = null
  }
}
