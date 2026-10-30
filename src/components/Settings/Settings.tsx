import { useState, useEffect } from 'react'
import { Settings as SettingsIcon, Eye, EyeOff, Save, Globe } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import './Settings.css'

export default function SettingsView() {
  const apiKey = useAppStore((s) => s.apiKey)
  const setApiKey = useAppStore((s) => s.setApiKey)
  const [showKey, setShowKey] = useState(false)
  const [localKey, setLocalKey] = useState(apiKey)
  const [saved, setSaved] = useState(false)
  const [model, setModel] = useState('gemini-3.5-flash')
  const [fallback, setFallback] = useState('ollama')
  const [confirmDelete, setConfirmDelete] = useState(true)
  const [noAutoPassword, setNoAutoPassword] = useState(true)
  const [askBeforeEmail, setAskBeforeEmail] = useState(true)
  const [chromeProfile, setChromeProfile] = useState('')
  const [chromeProfiles, setChromeProfiles] = useState<{folder: string, name: string, email: string, gaia_name: string}[]>([])
  const [profilesLoading, setProfilesLoading] = useState(true)
  const [saveError, setSaveError] = useState<string | null>(null)

  // Load from backend on mount
  useEffect(() => {
    const loadAllSettings = async () => {
      try {
        const res = await fetch('http://127.0.0.1:8765/api/settings/all')
        if (!res.ok) throw new Error(`Backend returned HTTP ${res.status}`)
        const data = await res.json()
        if (data.apiKey) { setApiKey(data.apiKey); setLocalKey(data.apiKey) }
        if (data.model) setModel(data.model)
        if (data.fallback) setFallback(data.fallback)
        if (data.confirm_delete !== undefined) setConfirmDelete(data.confirm_delete === 'true')
        if (data.no_auto_password !== undefined) setNoAutoPassword(data.no_auto_password === 'true')
        if (data.ask_before_email !== undefined) setAskBeforeEmail(data.ask_before_email === 'true')
        if (data.chrome_profile !== undefined) setChromeProfile(data.chrome_profile)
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

    // Fetch Chrome profiles
    const loadProfiles = async () => {
      try {
        const res = await fetch('http://127.0.0.1:8765/api/chrome/profiles')
        const data = await res.json()
        setChromeProfiles(data.profiles || [])
        if (data.selected) setChromeProfile(data.selected)
      } catch (err) {
        console.error('Failed to load Chrome profiles:', err)
      } finally {
        setProfilesLoading(false)
      }
    }
    loadProfiles()
  }, [setApiKey])

  const handleSave = async () => {
    setSaveError(null)
    const settings = {
      apiKey: localKey,
      model,
      confirm_delete: confirmDelete ? 'true' : 'false',
      no_auto_password: noAutoPassword ? 'true' : 'false',
      ask_before_email: askBeforeEmail ? 'true' : 'false',
      chrome_profile: chromeProfile,
      fallback,
    }
    let savedSuccessfully = false

    // Try IPC first (Electron)
    if (window.electronAPI) {
      try {
        const res = await window.electronAPI.saveSettings(settings)
        if (res?.status === 'success') savedSuccessfully = true
        else throw new Error(res?.error || 'Settings save failed')
      } catch (err) {
        console.warn('IPC settings save failed, trying REST fallback:', err)
      }
    }

    if (!savedSuccessfully) {
      try {
        await fetch('http://127.0.0.1:8765/api/settings/all', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(settings),
        })
        .then((res) => { if (!res.ok) throw new Error(`Backend returned HTTP ${res.status}`) })
        savedSuccessfully = true
      } catch (err) {
        console.error('Direct REST save also failed:', err)
        setSaveError('Could not save settings. Check that GhostDesk backend is running and try again.')
      }
    }

    if (!savedSuccessfully) return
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
                <option value="gemini-3.5-flash">Gemini 3.5 Flash (Recommended — Fast &amp; Reliable)</option>
                <option value="gemini-3.7-flash">Gemini 3.7 Flash (High Reasoning)</option>
                <option value="gemini-3.5-flash-lite">Gemini 3.5 Flash Lite (Ultra Fast)</option>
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

        {/* Browser */}
        <section className="settings-section">
          <h3 className="settings-section-title">🌐 Browser</h3>
          <div className="settings-card">
            <div className="settings-field">
              <label className="settings-label">Chrome Profile</label>
              <select
                className="settings-select"
                value={chromeProfile}
                onChange={(e) => setChromeProfile(e.target.value)}
                disabled={profilesLoading}
              >
                <option value="">GhostDesk Browser (Isolated — No logins)</option>
                {chromeProfiles.map((p) => (
                  <option key={p.folder} value={p.folder}>
                    {p.name}{p.email ? ` (${p.email})` : ''}
                  </option>
                ))}
              </select>
              <span className="settings-hint">
                {chromeProfile
                  ? '✅ Will use your real Chrome logins, cookies, and sessions'
                  : 'Select a Chrome profile to use your existing logins for browser tasks'}
              </span>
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
        {saveError && <p className="settings-hint" role="alert">{saveError}</p>}
      </div>
    </div>
  )
}
