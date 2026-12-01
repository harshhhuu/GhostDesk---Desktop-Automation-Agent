import { useState } from 'react'
import { Wrench, Globe, Monitor, FileCode, CheckCircle2, Search, Cpu, ShieldCheck } from 'lucide-react'
import '../LiveView/LiveView.css'
import './ToolsManager.css'

interface ToolItem {
  id: string
  name: string
  category: 'browser' | 'desktop' | 'system'
  description: string
  usage: string
  status: 'active' | 'enabled'
}

const TOOLS_INVENTORY: ToolItem[] = [
  // Browser Tools (20)
  { id: 'navigate', name: 'navigate', category: 'browser', description: 'Navigate to any web URL with auto network-idle wait', usage: 'url: "https://..."', status: 'active' },
  { id: 'click', name: 'click', category: 'browser', description: 'Smart click element using CSS, text, role, or placeholder match', usage: 'selector: "button.submit", description: "Submit"', status: 'active' },
  { id: 'type', name: 'type', category: 'browser', description: 'Input text into form fields with optional auto-clear', usage: 'selector: "input[type=text]", text: "search query"', status: 'active' },
  { id: 'extract_text', name: 'extract_text', category: 'browser', description: 'Extract inner text from DOM elements or entire page body', usage: 'selector: ".product-title" (default: "body")', status: 'active' },
  { id: 'screenshot', name: 'screenshot', category: 'browser', description: 'Capture viewport image encoded as base64 PNG', usage: '(no parameters required)', status: 'active' },
  { id: 'scroll', name: 'scroll', category: 'browser', description: 'Smooth mouse-wheel scroll up or down by pixel delta', usage: 'direction: "down" | "up", amount: 500', status: 'active' },
  { id: 'wait', name: 'wait', category: 'browser', description: 'Pause execution for dynamic content and animations', usage: 'seconds: 2.0', status: 'active' },
  { id: 'keyboard', name: 'keyboard', category: 'browser', description: 'Send standard keyboard keys (Enter, Escape, Tab)', usage: 'key: "Enter"', status: 'active' },
  { id: 'keyboard_combo', name: 'keyboard_combo', category: 'browser', description: 'Send key combinations (Ctrl+A, Ctrl+C, Ctrl+V) for Google Docs/Sheets', usage: 'keys: "Control+a"', status: 'active' },
  { id: 'select_option', name: 'select_option', category: 'browser', description: 'Select dropdown items from native <select> elements', usage: 'selector: "select#country", value: "IN"', status: 'active' },
  { id: 'check_checkbox', name: 'check_checkbox', category: 'browser', description: 'Check or uncheck boolean checkboxes and toggles', usage: 'selector: "input#terms", checked: true', status: 'active' },
  { id: 'upload_file', name: 'upload_file', category: 'browser', description: 'Attach local file to file input elements', usage: 'selector: "input[type=file]", file_path: "..."', status: 'active' },
  { id: 'download_file', name: 'download_file', category: 'browser', description: 'Trigger and intercept file downloads to ~/Downloads', usage: 'url: "https://.../report.pdf"', status: 'active' },
  { id: 'new_tab', name: 'new_tab', category: 'browser', description: 'Open fresh browser tab with optional target URL', usage: 'url: "https://..."', status: 'active' },
  { id: 'switch_tab', name: 'switch_tab', category: 'browser', description: 'Switch active tab by 0-based page index', usage: 'index: 1', status: 'active' },
  { id: 'close_tab', name: 'close_tab', category: 'browser', description: 'Close current tab and switch to previous tab', usage: '(no parameters required)', status: 'active' },
  { id: 'hover', name: 'hover', category: 'browser', description: 'Hover cursor over element for flyout menus and tooltips', usage: 'selector: "nav.dropdown-toggle"', status: 'active' },
  { id: 'drag_drop', name: 'drag_drop', category: 'browser', description: 'Drag element from source locator and drop on target', usage: 'from_selector: "#item", to_selector: "#cart"', status: 'active' },
  { id: 'go_back', name: 'go_back', category: 'browser', description: 'Navigate backward in session history', usage: '(no parameters required)', status: 'active' },
  { id: 'go_forward', name: 'go_forward', category: 'browser', description: 'Navigate forward in session history', usage: '(no parameters required)', status: 'active' },

  // Desktop Tools (9)
  { id: 'open_app', name: 'open_app', category: 'desktop', description: 'Visibly launch Windows applications (PowerPoint, Word, Notepad, etc.)', usage: 'name: "powerpoint" | "winword" | "calc"', status: 'active' },
  { id: 'open_folder', name: 'open_folder', category: 'desktop', description: 'Visibly open File Explorer to Desktop, Documents, Downloads, or any path', usage: 'path: "downloads" | "desktop" | "C:/..."', status: 'active' },
  { id: 'close_app', name: 'close_app', category: 'desktop', description: 'Gracefully or forcefully terminate processes by name or window title', usage: 'name: "notepad.exe" | "calculator"', status: 'active' },
  { id: 'focus_window', name: 'focus_window', category: 'desktop', description: 'Bring matching window to the foreground and restore focus', usage: 'title: "PowerPoint" | "Google Chrome"', status: 'active' },
  { id: 'list_windows', name: 'list_windows', category: 'desktop', description: 'Enumerate all visible Windows GUI windows on screen', usage: '(no parameters required)', status: 'active' },
  { id: 'desktop_click', name: 'desktop_click', category: 'desktop', description: 'Click anywhere on screen via global (x, y) coordinates', usage: 'x: 500, y: 300', status: 'active' },
  { id: 'desktop_type', name: 'desktop_type', category: 'desktop', description: 'Type text into foreground window using fast clipboard injection', usage: 'text: "Meeting notes content..."', status: 'active' },
  { id: 'desktop_hotkey', name: 'desktop_hotkey', category: 'desktop', description: 'Trigger native Windows hotkeys (Ctrl+S, Alt+F4, Win+E)', usage: 'keys: "ctrl+s" | "alt+f4"', status: 'active' },
  { id: 'desktop_screenshot', name: 'desktop_screenshot', category: 'desktop', description: 'Take high-resolution screenshot across all physical monitors', usage: '(no parameters required)', status: 'active' },

  // File & System Tools (9)
  { id: 'file_create', name: 'file_create', category: 'system', description: 'Create file on disk with full parent directory creation', usage: 'path: "C:/.../doc.txt", content: "..."', status: 'active' },
  { id: 'file_read', name: 'file_read', category: 'system', description: 'Read UTF-8 file contents from local storage', usage: 'path: "C:/.../notes.txt"', status: 'active' },
  { id: 'file_move', name: 'file_move', category: 'system', description: 'Rename or move file/directory between paths', usage: 'source: "old.txt", destination: "new.txt"', status: 'active' },
  { id: 'file_delete', name: 'file_delete', category: 'system', description: 'Safely delete file or directory with system safety protection', usage: 'path: "temp.txt"', status: 'active' },
  { id: 'file_list', name: 'file_list', category: 'system', description: 'List contents of directory with file types and human-readable sizes', usage: 'path: "downloads" | "desktop" | "C:/..."', status: 'active' },
  { id: 'run_command', name: 'run_command', category: 'system', description: 'Execute PowerShell script with output capture and safety guardrails', usage: 'command: "Get-Process | Select -First 5"', status: 'active' },
  { id: 'run_python', name: 'run_python', category: 'system', description: 'Isolated Python script engine with pptx, docx, openpyxl, win32com, and OneDrive resolver', usage: 'code: "prs = Presentation(); ..."', status: 'active' },
  { id: 'clipboard_get', name: 'clipboard_get', category: 'system', description: 'Read current text content from Windows system clipboard', usage: '(no parameters required)', status: 'active' },
  { id: 'clipboard_set', name: 'clipboard_set', category: 'system', description: 'Write string content to Windows system clipboard', usage: 'text: "Copied text"', status: 'active' },
]

export default function ToolsManager() {
  const [filter, setFilter] = useState<'all' | 'browser' | 'desktop' | 'system'>('all')
  const [search, setSearch] = useState('')

  const filteredTools = TOOLS_INVENTORY.filter(tool => {
    const matchesFilter = filter === 'all' || tool.category === filter
    const matchesSearch = tool.name.toLowerCase().includes(search.toLowerCase()) ||
                          tool.description.toLowerCase().includes(search.toLowerCase())
    return matchesFilter && matchesSearch
  })

  return (
    <div className="view-container">
      <div className="view-header">
        <Wrench size={20} />
        <h2>Tool & Capability Engine</h2>
        <span className="tools-badge">
          <Cpu size={14} />
          {TOOLS_INVENTORY.length} Active Tools
        </span>
      </div>

      <div className="tools-toolbar">
        <div className="tools-search-box">
          <Search size={16} className="tools-search-icon" />
          <input
            type="text"
            placeholder="Search tools, capabilities, commands..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="tools-search-input"
          />
        </div>

        <div className="tools-filters">
          <button
            className={`tools-filter-btn ${filter === 'all' ? 'active' : ''}`}
            onClick={() => setFilter('all')}
          >
            All ({TOOLS_INVENTORY.length})
          </button>
          <button
            className={`tools-filter-btn ${filter === 'browser' ? 'active' : ''}`}
            onClick={() => setFilter('browser')}
          >
            <Globe size={14} /> Browser (20)
          </button>
          <button
            className={`tools-filter-btn ${filter === 'desktop' ? 'active' : ''}`}
            onClick={() => setFilter('desktop')}
          >
            <Monitor size={14} /> Desktop (9)
          </button>
          <button
            className={`tools-filter-btn ${filter === 'system' ? 'active' : ''}`}
            onClick={() => setFilter('system')}
          >
            <FileCode size={14} /> Files & OS (9)
          </button>
        </div>
      </div>

      <div className="tools-grid">
        {filteredTools.map(tool => (
          <div key={tool.id} className="tool-card">
            <div className="tool-card-top">
              <span className={`tool-category-badge category-${tool.category}`}>
                {tool.category === 'browser' && <Globe size={12} />}
                {tool.category === 'desktop' && <Monitor size={12} />}
                {tool.category === 'system' && <FileCode size={12} />}
                {tool.category.toUpperCase()}
              </span>
              <span className="tool-status-badge">
                <CheckCircle2 size={12} />
                READY
              </span>
            </div>

            <div className="tool-name">{tool.name}</div>
            <p className="tool-desc">{tool.description}</p>

            <div className="tool-usage-box">
              <code>{tool.usage}</code>
            </div>
          </div>
        ))}
      </div>

      <div className="tools-footer-info">
        <ShieldCheck size={16} />
        <span>All 38 tools are verified, sandboxed with safety blocklists, and natively accessible by the Gemini Cognitive Planner.</span>
      </div>
    </div>
  )
}
