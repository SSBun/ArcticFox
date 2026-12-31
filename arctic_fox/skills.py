"""ArcticFox - Skills loader and registry."""
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from arctic_fox.config import CONFIG_DIR

# Skills directory
SKILLS_DIR = CONFIG_DIR / "skills"


def ensure_skills_dir():
    """Ensure skills directory exists."""
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)


def get_skill_directories() -> List[Path]:
    """Get all skill directories in the skills directory.

    Returns:
        List of skill directories (containing SKILL.md).
    """
    ensure_skills_dir()
    skill_dirs = []
    for d in SKILLS_DIR.iterdir():
        if d.is_dir() and (d / "SKILL.md").exists():
            skill_dirs.append(d)
    return sorted(skill_dirs)


def parse_skill_md(skill_dir: Path) -> Optional[Dict[str, Any]]:
    """Parse SKILL.md file with YAML frontmatter.

    Args:
        skill_dir: Path to the skill directory.

    Returns:
        Dict with skill metadata and content, or None if parsing fails.
    """
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return None

    try:
        content = skill_md.read_text(encoding="utf-8")

        # Parse YAML frontmatter
        frontmatter_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
        if not frontmatter_match:
            return None

        frontmatter_yaml = frontmatter_match.group(1)
        metadata = yaml.safe_load(frontmatter_yaml)
        if not metadata:
            return None

        # Validate required fields
        if not metadata.get("name") or not metadata.get("description"):
            return None

        # Get the body (instructions)
        body = content[frontmatter_match.end():].strip()

        return {
            "name": metadata["name"],
            "description": metadata["description"],
            "instructions": body,
            "dir": skill_dir,
        }

    except Exception as e:
        return None


def load_skill(skill_dir: Path) -> Optional[Dict[str, Any]]:
    """Load a single skill from a directory.

    Args:
        skill_dir: Path to the skill directory.

    Returns:
        Dict with skill info, or None if loading fails.
    """
    skill_data = parse_skill_md(skill_dir)
    if skill_data is None:
        return None

    # Get additional resources
    resources = []
    for f in skill_dir.iterdir():
        if f.name == "SKILL.md":
            continue
        if f.is_file():
            resources.append(f.name)
        elif f.is_dir():
            resources.append(f"{f.name}/")

    skill_data["resources"] = resources
    return skill_data


def load_all_skills() -> List[Dict[str, Any]]:
    """Load all enabled skills.

    Returns:
        List of skill data dicts.
    """
    from arctic_fox.config import load_config, get_enabled_skills, is_skill_enabled

    config = load_config()
    enabled_skills = get_enabled_skills()

    all_skills = []
    skill_dirs = get_skill_directories()

    for skill_dir in skill_dirs:
        skill_name = skill_dir.name

        # Skip if skill is not enabled (if we have enabled skills list)
        if enabled_skills and not is_skill_enabled(skill_name):
            continue

        skill_data = load_skill(skill_dir)
        if skill_data:
            all_skills.append(skill_data)

    return all_skills


def get_skill_metadata() -> List[Dict[str, str]]:
    """Get metadata (name, description) of all skills for system prompt.

    Returns:
        List of dicts with name and description.
    """
    from arctic_fox.config import is_skill_enabled

    metadata = []
    skill_dirs = get_skill_directories()

    for skill_dir in skill_dirs:
        skill_name = skill_dir.name
        if not is_skill_enabled(skill_name):
            continue

        skill_data = load_skill(skill_dir)
        if skill_data:
            metadata.append({
                "name": skill_data["name"],
                "description": skill_data["description"],
            })

    return metadata


def get_skill_instructions(skill_name: str) -> Optional[str]:
    """Get instructions for a specific skill.

    Args:
        skill_name: Name of the skill.

    Returns:
        Skill instructions as string, or None if not found/disabled.
    """
    from arctic_fox.config import is_skill_enabled

    if not is_skill_enabled(skill_name):
        return None

    skill_dir = SKILLS_DIR / skill_name
    if not skill_dir.exists():
        return None

    skill_data = load_skill(skill_dir)
    if skill_data:
        return skill_data["instructions"]

    return None


def get_available_skills() -> List[Dict[str, Any]]:
    """Get all available skills with their metadata.

    Returns:
        List of dicts with skill information.
    """
    from arctic_fox.config import is_skill_enabled

    skills = []
    skill_dirs = get_skill_directories()

    for skill_dir in skill_dirs:
        skill_name = skill_dir.name
        skill_data = load_skill(skill_dir)

        if skill_data:
            skills.append({
                "name": skill_name,
                "enabled": is_skill_enabled(skill_name),
                "description": skill_data.get("description", ""),
                "resources": skill_data.get("resources", []),
                "dir": str(skill_dir),
            })
        else:
            # Skill exists but failed to load
            skills.append({
                "name": skill_name,
                "enabled": False,
                "description": "Failed to load skill",
                "resources": [],
                "dir": str(skill_dir),
                "error": "Invalid SKILL.md format",
            })

    return skills


def get_skill_names() -> List[str]:
    """Get names of all available skills.

    Returns:
        List of skill names.
    """
    return [d.name for d in get_skill_directories()]


def validate_skill(skill_dir: Path) -> Dict[str, Any]:
    """Validate a skill directory structure.

    Args:
        skill_dir: Path to the skill directory.

    Returns:
        Dict with validation result.
    """
    skill_name = skill_dir.name
    result = {"valid": False, "name": skill_name, "errors": [], "description": ""}

    # Check directory exists
    if not skill_dir.exists():
        result["errors"].append("Skill directory does not exist")
        return result

    # Check SKILL.md exists
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        result["errors"].append("SKILL.md not found")
        return result

    # Try to parse the skill
    skill_data = parse_skill_md(skill_dir)
    if skill_data is None:
        result["errors"].append("Invalid SKILL.md format (missing or invalid YAML frontmatter)")
        return result

    result["valid"] = True
    result["description"] = skill_data.get("description", "")
    return result


def create_skill_template(skill_name: str) -> Path:
    """Create a new skill from template.

    Args:
        skill_name: Name of the skill to create.

    Returns:
        Path to the created skill directory.
    """
    ensure_skills_dir()

    # Sanitize skill name - lowercase, numbers, hyphens
    safe_name = "".join(c for c in skill_name.lower() if c.isalnum() or c == "-")
    if not safe_name or not safe_name[0].isalpha():
        raise ValueError(f"Invalid skill name: {skill_name}")

    skill_dir = SKILLS_DIR / safe_name

    if skill_dir.exists():
        raise ValueError(f"Skill already exists: {safe_name}")

    skill_dir.mkdir(parents=True, exist_ok=True)

    skill_md_content = f"""---
name: {safe_name}
description: Brief description of what this Skill does and when to use it. Include both what the Skill does and when Claude should use it.
---

# {safe_name.title()}

## Instructions
[Clear, step-by-step guidance for the agent to follow]

## Examples
[Concrete examples of using this Skill]
"""

    (skill_dir / "SKILL.md").write_text(skill_md_content)

    return skill_dir
