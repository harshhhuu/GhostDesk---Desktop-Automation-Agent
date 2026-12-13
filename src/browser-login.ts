import { browserSessionPersistence, GoogleAuthProvider, setPersistence, signInWithPopup, signOut } from 'firebase/auth'
import { auth, googleProvider } from './firebase'

const button = document.querySelector<HTMLButtonElement>('button')!
const status = document.querySelector<HTMLElement>('[role=status]')!
const state = location.hash.slice(1)
history.replaceState(null, '', '/')
setPersistence(auth, browserSessionPersistence).then(() => { button.disabled = false }).catch(() => {
  status.textContent = 'Allow browser storage, then restart sign-in from GhostDesk.'
})
button.onclick = async () => {
  button.disabled = true
  try {
    const result = await signInWithPopup(auth, googleProvider)
    const token = GoogleAuthProvider.credentialFromResult(result)?.idToken
    if (!token) throw new Error('Google did not return an identity token.')
    const response = await fetch('/complete', { method: 'POST', headers: { 'X-GhostDesk-State': state }, body: token })
    if (!response.ok) throw new Error('Restart sign-in from GhostDesk.')
    status.textContent = 'Return to GhostDesk. You can close this tab.'
    button.hidden = true
  } catch (error) {
    status.textContent = error instanceof Error ? error.message : 'Sign-in failed. Please retry.'
    button.disabled = false
  } finally {
    await signOut(auth)
  }
}
