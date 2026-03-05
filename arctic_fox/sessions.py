"""ArcticFox - Session management for chat history."""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

from arctic_fox.config import CONFIG_DIR


SESSIONS_DIR = CONFIG_DIR / "sessions"


def ensure_sessions_dir():
    """Ensure sessions directory exists."""
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def list_sessions() -> List[Dict[str, str]]:
    """List all saved sessions."""
    ensure_sessions_dir()
    sessions = []

    for session_file in SESSIONS_DIR.glob("*.json"):
        try:
            with open(session_file) as f:
                data = json.load(f)

            sessions.append({
                "name": session_file.stem,
                "created": data.get("created", ""),
                "message_count": len(data.get("messages", [])),
                "provider": data.get("provider", "unknown"),
                "model": data.get("model", "unknown"),
            })
        except Exception:
            # Skip corrupted files
            continue

    # Sort by created time (newest first)
    sessions.sort(key=lambda x: x.get("created", ""), reverse=True)
    return sessions


def save_session(name: str, messages: List[tuple], provider: str, model: str) -> str:
    """Save a chat session."""
    ensure_sessions_dir()

    # Sanitize session name
    safe_name = name.replace("/", "-").replace("\\", "-").replace(" ", "_")
    session_file = SESSIONS_DIR / f"{safe_name}.json"

    # Prepare session data
    session_data = {
        "name": safe_name,
        "created": datetime.now().isoformat(),
        "provider": provider,
        "model": model,
        "messages": [
            {"role": role, "content": content}
            for role, content in messages
        ],
    }

    with open(session_file, "w") as f:
        json.dump(session_data, f, indent=2)

    return str(session_file)


def load_session(name: str) -> Optional[Dict]:
    """Load a chat session."""
    ensure_sessions_dir()

    # Sanitize session name
    safe_name = name.replace("/", "-").replace("\\", "-").replace(" ", "_")
    session_file = SESSIONS_DIR / f"{safe_name}.json"

    if not session_file.exists():
        return None

    with open(session_file) as f:
        return json.load(f)


def delete_session(name: str) -> bool:
    """Delete a chat session."""
    ensure_sessions_dir()

    # Sanitize session name
    safe_name = name.replace("/", "-").replace("\\", "-").replace(" ", "_")
    session_file = SESSIONS_DIR / f"{safe_name}.json"

    if not session_file.exists():
        return False

    session_file.unlink()
    return True


def get_session_path(name: str) -> Path:
    """Get the path to a session file."""
    ensure_sessions_dir()
    safe_name = name.replace("/", "-").replace("\\", "-").replace(" ", "_")
    return SESSIONS_DIR / f"{safe_name}.json"
