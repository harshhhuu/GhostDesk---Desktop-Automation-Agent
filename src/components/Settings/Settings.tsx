import { useState, useEffect } from 'react'
import { Settings as SettingsIcon, Eye, EyeOff, Save } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import './Settings.css'

export default function SettingsView() {
  const apiKey = useAppStore((s) => s.apiKey)
  const setApiKey = useAppStore((s) => s.setApiKey)
  const [showKey, setShowKey] = useState(false)
  const [localKey, setLocalKey] = useState(apiKey)
  const [saved, setSaved] = useState(false)
  const [model, setModel] = useState('gemini-3.6-flash')
  const [fallback, setFallback] = useState('ollama')
  const [confirmDelete, setConfirmDelete] = useState(true)
  const [noAutoPassword, setNoAutoPassword] = useState(true)
  const [askBeforeEmail, setAskBeforeEmail] = useState(true)

  // Load from backend on mount
  useEffect(() => {
    const loadAllSettings = async () => {
      try {
        const res = await fetch('http://127.0.0.1:8765/api/settings/all')
        const data = await res.json()
        if (data.apiKey) { setApiKey(data.apiKey); setLocalKey(data.apiKey) }
        if (data.model) setModel(data.model)
        if (data.confirm_delete !== undefined) setConfirmDelete(data.confirm_delete === 'true')
        if (data.no_auto_password !== undefined) setNoAutoPassword(data.no_auto_password === 'true')
        if (data.ask_before_email !== undefined) setAskBeforeEmail(data.ask_before_email === 'true')
      } catch {
        // Fallback to IPC
        if (window.electronAPI) {
          try {
            const res = await window.electronAPI.loadSettings()
            if (res.apiKey) { setApiKey(res.apiKey); setLocalKey(res.apiKey) }
          } catch (err) { console.error(err) }
        }
      }
    }
    loadAllSettings()
  }, [setApiKey])

  const wsSendMessage = useAppStore((s) => s.wsSendMessage)

  const handleSave = async () => {
    let savedViaIPC = false

    // Try IPC first (Electron)
    if (window.electronAPI) {
      try {
        const res = await window.electronAPI.saveSettings(localKey)
        if (res?.status === 'success') savedViaIPC = true
      } catch (err) {
        console.warn('IPC save failed, trying WebSocket fallback:', err)
      }
    }

    // Fallback: send via WebSocket (includes all settings)
    if (!savedViaIPC && wsSendMessage) {
      wsSendMessage('settings:update', {
        apiKey: localKey,
        model,
        confirm_delete: confirmDelete ? 'true' : 'false',
        no_auto_password: noAutoPassword ? 'true' : 'false',
        ask_before_email: askBeforeEmail ? 'true' : 'false',
      })
    }

    // Also try direct REST call as last resort
    if (!savedViaIPC) {
      try {
        await fetch('http://127.0.0.1:8765/api/settings/all', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            apiKey: localKey,
            model,
            confirm_delete: confirmDelete ? 'true' : 'false',
            no_auto_password: noAutoPassword ? 'true' : 'false',
            ask_before_email: askBeforeEmail ? 'true' : 'false',
          }),
        })
        savedViaIPC = true
      } catch (err) {
        console.error('Direct REST save also failed:', err)
      }
    }

    setApiKey(localKey)
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  return (
    <div className="view-container">
      <div className="view-header">
        <SettingsIcon size={20} />
        <h2>Settings</h2>
      </div>

      <div className="settings-content">
        {/* AI Configuration */}
        <section className="settings-section">
          <h3 className="settings-section-title">🤖 AI Configuration</h3>
          <div className="settings-card">
            <div className="settings-field">
              <label className="settings-label">Gemini API Key</label>
              <div className="settings-input-group">
                <input
                  type={showKey ? 'text' : 'password'}
                  className="settings-input"
                  placeholder="Paste your API key from ai.google.dev"
                  value={localKey}
                  onChange={(e) => setLocalKey(e.target.value)}
                />
                <button
                  className="settings-input-toggle"
                  onClick={() => setShowKey(!showKey)}
                  title={showKey ? 'Hide' : 'Show'}
                >
                  {showKey ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
              <span className="settings-hint">
                Free at{' '}
                <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">
                  aistudio.google.com ↗
                </a>
              </span>
            </div>

            <div className="settings-field">
              <label className="settings-label">Model</label>
              <select
                className="settings-select"
                value={model}
                onChange={(e) => setModel(e.target.value)}
              >
                <option value="gemini-3.6-flash">Gemini 3.6 Flash (Recommended)</option>
                <option value="gemini-3.6-pro">Gemini 3.6 Pro (Complex Tasks)</option>
                <option value="gemini-flash-latest">Gemini Flash (Latest)</option>
              </select>
            </div>

            <div className="settings-field">
              <label className="settings-label">Fallback</label>
              <select
                className="settings-select"
                value={fallback}
                onChange={(e) => setFallback(e.target.value)}
              >
                <option value="ollama">Ollama (Local — Offline)</option>
                <option value="none">None</option>
              </select>
            </div>
          </div>
        </section>

        {/* Safety */}
        <section className="settings-section">
          <h3 className="settings-section-title">🛡️ Safety</h3>
          <div className="settings-card">
            <label className="settings-checkbox">
              <input
                type="checkbox"
                checked={confirmDelete}
                onChange={(e) => setConfirmDelete(e.target.checked)}
              />
              <span>Confirm before deleting files</span>
            </label>
            <label className="settings-checkbox">
              <input
                type="checkbox"
                checked={noAutoPassword}
                onChange={(e) => setNoAutoPassword(e.target.checked)}
              />
              <span>Never enter passwords automatically</span>
            </label>
            <label className="settings-checkbox">
              <input
                type="checkbox"
                checked={askBeforeEmail}
                onChange={(e) => setAskBeforeEmail(e.target.checked)}
              />
              <span>Ask before sending emails</span>
            </label>
          </div>
        </section>

        {/* Save */}
        <button className={`settings-save ${saved ? 'saved' : ''}`} onClick={handleSave}>
          {saved ? (
            <>✅ Saved!</>
          ) : (
            <>
              <Save size={16} />
              Save Settings
            </>
          )}
        </button>
      </div>
    </div>
  )
}
