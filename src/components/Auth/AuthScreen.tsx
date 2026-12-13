import { useState } from 'react'
import { GoogleAuthProvider, signInWithCredential } from 'firebase/auth'
import { auth } from '../../firebase'
import { useAppStore } from '../../stores/appStore'
import { Ghost } from 'lucide-react'
import './Auth.css'

export default function AuthScreen() {
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const setUser = useAppStore((s) => s.setUser)

  const handleGoogleSignIn = async () => {
    setIsLoading(true)
    setError(null)
    try {
      if (!window.electronAPI) throw new Error('Open the desktop app to sign in.')
      const token = await window.electronAPI.googleLogin()
      const result = await signInWithCredential(auth, GoogleAuthProvider.credential(token))
      const firebaseUser = result.user

      // Save to backend
      const response = await fetch('http://127.0.0.1:8765/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          uid: firebaseUser.uid,
          email: firebaseUser.email || '',
          displayName: firebaseUser.displayName || '',
          photoURL: firebaseUser.photoURL || '',
        }),
      })
      if (!response.ok) throw new Error(`Backend login failed (HTTP ${response.status}). Please try again.`)

      // Update Zustand store
      const userData = {
        uid: firebaseUser.uid,
        email: firebaseUser.email || '',
        displayName: firebaseUser.displayName || '',
        photoURL: firebaseUser.photoURL || '',
      }
      setUser(userData)

      // Persist to localStorage
      localStorage.setItem('ghostdesk_user', JSON.stringify(userData))
    } catch (err: any) {
      console.error('Google sign-in error:', err)
      if (err.code === 'auth/popup-closed-by-user') {
        setError('Sign-in cancelled.')
      } else if (err.code === 'auth/network-request-failed') {
        setError('Network error. Check your internet connection.')
      } else {
        setError(err.message || 'Sign-in failed. Please try again.')
      }
    } finally {
      setIsLoading(false)
    }
  }

  const handleGuestMode = () => {
    const guestUser = {
      uid: 'guest',
      email: 'guest@ghostdesk.local',
      displayName: 'Guest User',
      photoURL: '',
    }
    setUser(guestUser)
    localStorage.setItem('ghostdesk_user', JSON.stringify(guestUser))
  }

  return (
    <div className="auth-screen">
      <div className="auth-card">
        <div className="auth-logo">
          <div className="auth-logo-icon">
            <Ghost size={32} strokeWidth={2} />
          </div>
          <h1 className="auth-title">GhostDesk</h1>
          <p className="auth-subtitle">Your invisible AI coworker for Windows</p>
        </div>

        <div className="auth-actions">
          <button
            className="auth-google-btn"
            onClick={handleGoogleSignIn}
            disabled={isLoading}
          >
            <svg viewBox="0 0 24 24" width="20" height="20" className="google-icon">
              <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 01-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z"/>
              <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
              <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
              <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
            </svg>
            {isLoading ? 'Waiting for your browser?' : 'Continue with Google'}
          </button>

          {isLoading && <button onClick={() => window.electronAPI?.cancelGoogleLogin()}>Cancel sign-in</button>}

          <div className="auth-divider">
            <span>or</span>
          </div>

          <button className="auth-guest-btn" disabled={isLoading} onClick={handleGuestMode}>
            Continue as Guest
          </button>
        </div>

        {error && <p className="auth-error">{error}</p>}

        <p className="auth-footer">
          Chat history is saved on this device. AI tasks send context to your configured model provider.
        </p>
      </div>
    </div>
  )
}

