import os
import sys
from pathlib import Path

# GhostDesk configuration settings

# Running in packaged App Context vs Dev Mode
IS_FROZEN = getattr(sys, 'frozen', False)

if IS_FROZEN:
    # Production: relative to AppData
    if sys.platform == 'win32':
        APP_DATA_DIR = Path(os.environ.get('APPDATA', '~')).expanduser() / 'GhostDesk'
    else:
        APP_DATA_DIR = Path('~/.config/ghostdesk').expanduser()
else:
    # Dev: relative to workspace root
    APP_DATA_DIR = Path(__file__).parent.parent.resolve()

APP_DATA_DIR.mkdir(parents=True, exist_ok=True)

# Port allocations
WS_PORT = 8765
WS_HOST = "127.0.0.1"

# Database Configuration
DB_PATH = APP_DATA_DIR / "ghostdesk.db"
SCHEMA_PATH = Path(__file__).parent / "db" / "schema.sql"

# LLM Configuration
DEFAULT_MODEL = "gemini-3.5-flash"
FALLBACK_MODEL = "gemini-3.5-flash-lite"
