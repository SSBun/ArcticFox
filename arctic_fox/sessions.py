"""ArcticFox - Session management for chat history."""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple

from arctic_fox.config import CONFIG_DIR


SESSIONS_DIR = CONFIG_DIR / "sessions"


def ensure_sessions_dir():
    """Ensure sessions directory exists."""
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def generate_auto_save_name() -> str:
    """Generate an auto-save session name with timestamp."""
    now = datetime.now()
    return now.strftime("session_%Y%m%d_%H%M%S")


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


def list_sessions_for_resume() -> List[Dict[str, str]]:
    """List sessions formatted for resume menu selection."""
    sessions = list_sessions()
    result = []
    for i, session in enumerate(sessions, 1):
        # Format created time
        created = session.get("created", "")
        if created:
            try:
                dt = datetime.fromisoformat(created)
                created = dt.strftime("%Y-%m-%d %H:%M")
            except:
                pass

        result.append({
            "index": i,
            "name": session["name"],
            "created": created,
            "message_count": session["message_count"],
            "provider": session["provider"],
            "model": session["model"],
        })
    return result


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
        "updated": datetime.now().isoformat(),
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


def load_session_messages(name: str) -> Optional[List[tuple]]:
    """Load a chat session and return messages as tuples."""
    session = load_session(name)
    if not session:
        return None

    return [
        (msg["role"], msg["content"])
        for msg in session.get("messages", [])
    ]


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


def get_current_auto_save_session() -> Optional[Dict]:
    """Get the current auto-save session if it exists."""
    ensure_sessions_dir()

    # Find the most recent auto-save session
    auto_save_files = sorted(
        SESSIONS_DIR.glob("session_*.json"),
        key=lambda x: x.stat().st_mtime,
        reverse=True
    )

    if not auto_save_files:
        return None

    # Load the most recent auto-save
    try:
        with open(auto_save_files[0]) as f:
            return json.load(f)
    except Exception:
        return None


def update_current_auto_save(messages: List[tuple], provider: str, model: str, session_name: str = None) -> Optional[str]:
    """Update the current auto-save session with new messages.

    Args:
        messages: List of (role, content) tuples.
        provider: Provider name.
        model: Model name.
        session_name: Optional specific session name to use. If not provided,
                      updates the most recent auto-save session.

    Returns:
        Path to the saved session file.
    """
    if session_name:
        name = session_name
    else:
        current = get_current_auto_save_session()
        if current:
            name = current["name"]
        else:
            name = generate_auto_save_name()

    return save_session(name, messages, provider, model)
