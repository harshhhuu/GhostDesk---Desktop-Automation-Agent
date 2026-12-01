"""
GhostDesk Shared Utilities — Common helpers used across backend modules.
"""

import uuid
from datetime import datetime
from typing import Dict, Any


def create_envelope(msg_type: str, payload: Any) -> Dict[str, Any]:
    """Create a WebSocket message envelope with type, unique ID, and timestamp."""
    return {
        "type": msg_type,
        "id": str(uuid.uuid4()),
        "timestamp": datetime.now().isoformat(),
        "payload": payload,
    }
