"""Project configuration: sensible auto-detected defaults, optional ``mindmap.config.json``."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CONFIG_NAMES = ("mindmap.config.json", ".mindmap.json")

DEFAULT_EXCLUDE_DIRS = [
    ".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__", "node_modules", "dist", "build",
    "target", "out", ".idea", ".vscode", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox",
    ".next", ".nuxt", "coverage", "vendor", ".gradle", "obj", "site-packages", "mindmap-out",
]

LANGUAGES = {
    ".py": "python", ".pyw": "python",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".ts": "typescript", ".tsx": "typescript",
    ".go": "go", ".java": "java", ".kt": "kotlin", ".cs": "csharp", ".rs": "rust",
    ".php": "php", ".rb": "ruby",
}

KNOWN_KEYS = {
    "name", "version", "description", "lang", "include", "exclude_dirs", "extensions", "modules",
    "layers", "schema_files", "common_rules", "max_files_per_module", "max_symbols_per_file", "max_edges",
    "max_file_kb", "max_hotspots", "architecture_spec", "outline_markdown",
}

_LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$")


class ConfigError(ValueError):
    """Raised for an invalid ``mindmap.config.json``."""


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower().replace("ı", "i")).strip("_")
    return slug or "module"


@dataclass
class Config:
    root: Path
    name: str = ""
    version: str = ""
    description: str = ""
    lang: str = "en"
    include: list[str] = field(default_factory=list)
    exclude_dirs: set[str] = field(default_factory=lambda: set(DEFAULT_EXCLUDE_DIRS))
    extensions: set[str] = field(default_factory=lambda: set(LANGUAGES))
    modules: list[dict[str, Any]] = field(default_factory=list)
    layers: list[dict[str, Any]] = field(default_factory=list)
    schema_files: list[str] = field(default_factory=list)
    common_rules: list[str] = field(default_factory=list)
    max_files_per_module: int = 30
    max_symbols_per_file: int = 12
    max_edges: int = 90
    max_file_kb: int = 2048
    max_hotspots: int = 20
    architecture_spec: str = ""
    outline_markdown: str = ""
    config_path: Path | None = None

    @property
    def display_name(self) -> str:
        return self.name or self.root.name.replace("_", " ").replace("-", " ").title() or "Project"


def find_config(root: Path) -> Path | None:
    for name in CONFIG_NAMES:
        candidate = root / name
        if candidate.is_file():
            return candidate
    return None


def _safe_relative(root: Path, value: str, what: str) -> str:
    """Reject absolute paths / '..' escapes so a config can never point outside the project."""
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{what}: expected a non-empty string")
    if value.startswith(("/", "\\")):
        raise ConfigError(f"{what}: '{value}' must be a relative path inside the project")
    p = Path(value)
    if p.is_absolute() or bool(p.anchor) or ".." in p.parts:
        raise ConfigError(f"{what}: '{value}' must be a relative path inside the project")
    try:
        resolved = (root / p).resolve()
        if not resolved.is_relative_to(root.resolve()):
            raise ConfigError(f"{what}: '{value}' must stay inside the project")
    except OSError as exc:
        raise ConfigError(f"{what}: invalid path '{value}': {exc}") from exc
    return value.replace("\\", "/")


def load_config(root: Path, path: Path | None = None) -> Config:
    root = root.resolve()
    cfg = Config(root=root)
    path = path or find_config(root)
    if path is None:
        return cfg
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Cannot read {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: top level must be a JSON object")

    unknown = sorted(set(raw) - KNOWN_KEYS - {"$schema", "_comment"})
    if unknown:
        raise ConfigError(f"{path}: unknown key(s): {', '.join(unknown)}")

    cfg.config_path = path
    for key in ("name", "version", "description"):
        if key in raw:
            setattr(cfg, key, str(raw[key]))
    if "lang" in raw:
        if not _LANG_RE.match(str(raw["lang"])):
            raise ConfigError("lang: use a language code such as 'en' or 'tr'")
        cfg.lang = str(raw["lang"])
    if "include" in raw:
        cfg.include = [_safe_relative(root, v, "include") for v in raw["include"]]
    if "exclude_dirs" in raw:
        cfg.exclude_dirs |= {str(v) for v in raw["exclude_dirs"]}
    if "extensions" in raw:
        cfg.extensions = {("." + str(e).lstrip(".")).lower() for e in raw["extensions"]}
    if "schema_files" in raw:
        cfg.schema_files = [_safe_relative(root, v, "schema_files") for v in raw["schema_files"]]
    if "common_rules" in raw:
        if not isinstance(raw["common_rules"], list) or not all(isinstance(r, str) for r in raw["common_rules"]):
            raise ConfigError("common_rules: expected a list of strings")
        cfg.common_rules = [r.strip() for r in raw["common_rules"] if r.strip()]
    for key in ("max_files_per_module", "max_symbols_per_file", "max_edges", "max_file_kb", "max_hotspots"):
        if key in raw:
            if not isinstance(raw[key], int) or raw[key] < 1:
                raise ConfigError(f"{key}: expected a positive integer")
            setattr(cfg, key, raw[key])
    for key in ("architecture_spec", "outline_markdown"):
        if raw.get(key):
            setattr(cfg, key, _safe_relative(root, raw[key], key))

    for i, mod in enumerate(raw.get("modules", [])):
        if not isinstance(mod, dict) or not mod.get("title") or not isinstance(mod.get("include"), list):
            raise ConfigError(f"modules[{i}]: needs a 'title' and an 'include' list of glob patterns")
        entry = dict(mod)
        entry.setdefault("id", slugify(str(mod["title"])))
        entry["include"] = [str(g).replace("\\", "/") for g in mod["include"]]
        if "exclude" in mod:
            if not isinstance(mod["exclude"], list):
                raise ConfigError(f"modules[{i}].exclude: expected a list of glob patterns")
            entry["exclude"] = [str(g).replace("\\", "/") for g in mod["exclude"]]
        cfg.modules.append(entry)
    for i, layer in enumerate(raw.get("layers", [])):
        if not isinstance(layer, dict) or not layer.get("name") or not isinstance(layer.get("match"), list):
            raise ConfigError(f"layers[{i}]: needs a 'name' and a 'match' list of glob patterns")
        entry = dict(layer)
        entry.setdefault("id", slugify(str(layer["name"])))
        entry["match"] = [str(g).replace("\\", "/") for g in layer["match"]]
        cfg.layers.append(entry)
    return cfg
