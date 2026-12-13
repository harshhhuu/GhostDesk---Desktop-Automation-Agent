import { shell } from 'electron'
import { createServer } from 'node:http'
import { randomBytes } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

let cancel: (() => void) | undefined
export function cancelGoogleLogin() { cancel?.() }

export function startGoogleLogin(): Promise<string> {
  cancelGoogleLogin()
  const script = readFileSync(join(__dirname, '../auth/login.js'))
  const state = randomBytes(32).toString('hex')
  return new Promise((resolve, reject) => {
    let origin = ''
    const server = createServer((req, res) => {
      res.setHeader('Cache-Control', 'no-store')
      res.setHeader('Referrer-Policy', 'no-referrer')
      res.setHeader('X-Frame-Options', 'DENY')
      res.setHeader('X-Content-Type-Options', 'nosniff')
      if (!origin || 'http://' + req.headers.host !== origin) {
        res.writeHead(403).end()
      } else if (req.method === 'GET' && req.url === '/') {
        res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }).end(
          '<!doctype html><html lang="en"><meta charset="utf-8"><title>GhostDesk sign-in</title>' +
          '<main style="max-width:32rem;margin:16vh auto;font:1.1rem system-ui"><h1>Sign in to GhostDesk</h1>' +
          '<p>Choose your Google account to continue in the Windows app.</p><button disabled>Continue with Google</button>' +
          '<p role="status"></p></main><script src="/login.js"></script></html>')
      } else if (req.method === 'GET' && req.url === '/login.js') {
        res.writeHead(200, { 'Content-Type': 'application/javascript' }).end(script)
      } else if (req.method === 'POST' && req.url === '/complete' &&
                 req.headers.origin === origin && req.headers['x-ghostdesk-state'] === state) {
        let body = ''
        req.setEncoding('utf8').on('data', (chunk: string) => {
          body += chunk
          if (body.length > 16384) req.destroy()
        }).on('end', () => {
          if (!/^[\w-]+\.[\w-]+\.[\w-]+$/.test(body)) { res.writeHead(400).end(); return }
          res.writeHead(204).end()
          finish()
          resolve(body)
        })
      } else res.writeHead(404).end()
    })
    function finish() {
      clearTimeout(timer)
      server.close()
      if (cancel === abort) cancel = undefined
    }
    function fail(error: Error) { finish(); reject(error) }
    function abort() { fail(new Error('Sign-in cancelled.')) }
    const timer = setTimeout(() => fail(new Error('Sign-in timed out. Try again.')), 180000)
    cancel = abort
    server.on('error', fail)
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address()
      if (!addr || typeof addr === 'string') return abort()
      origin = 'http://localhost:' + addr.port
      shell.openExternal(origin + '/#' + state).catch(fail)
    })
  })
}
