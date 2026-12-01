// Firebase configuration for GhostDesk
// https://console.firebase.google.com → ghostdesk-f1d97

import { initializeApp } from 'firebase/app'
import { getAuth, GoogleAuthProvider } from 'firebase/auth'

const firebaseConfig = {
  apiKey: "AIzaSyCbNkJAjqVewR_FxkqbmKcV8tqOGxKHo_8",
  authDomain: "ghostdesk-f1d97.firebaseapp.com",
  projectId: "ghostdesk-f1d97",
  storageBucket: "ghostdesk-f1d97.firebasestorage.app",
  messagingSenderId: "251357466754",
  appId: "1:251357466754:web:a3affd505978474a95649b",
  measurementId: "G-Q2Q3Z14LTW"
}

const app = initializeApp(firebaseConfig)
export const auth = getAuth(app)
export const googleProvider = new GoogleAuthProvider()
export default app
