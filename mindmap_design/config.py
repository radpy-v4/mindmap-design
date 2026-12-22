"""Project configuration: sensible auto-detected defaults, optional ``mindmap.config.json``."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CONFIG_NAMES = ("mindmap.config.json", ".mindmap.json")

DEFAULT_EXCLUDE_DIRS = [
    ".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__", "node_modules", "dist", "build",
    "target", "out", ".idea", ".vscode", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox",
    ".next", ".nuxt", "coverage", "vendor", ".gradle", "obj", "site-packages", "mindmap-out",
]
# Sample / fixture / third-party trees: real source files, but not *this* project's architecture.
# Excluded by default (only below the scanned root - the root itself is never skipped) and reported
# by `build`, so users can opt back in with "unexclude_dirs".
NOISE_EXCLUDE_DIRS = ["examples", "example", "samples", "fixtures", "testdata", "test_data", "third_party"]
DEFAULT_EXCLUDE_DIRS += NOISE_EXCLUDE_DIRS

LANGUAGES = {
    ".py": "python", ".pyw": "python",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".ts": "typescript", ".tsx": "typescript",
    ".go": "go", ".java": "java", ".kt": "kotlin", ".cs": "csharp", ".rs": "rust",
    ".php": "php", ".rb": "ruby",
}

KNOWN_KEYS = {
    "name", "version", "description", "lang", "include", "exclude_dirs", "unexclude_dirs", "respect_gitignore",
    "extensions", "modules", "layers", "schema_files", "common_rules", "max_files_per_module",
    "max_symbols_per_file", "max_edges", "max_file_kb", "max_hotspots", "max_auto_module_files",
    "include_tests", "test_patterns", "architecture_spec", "outline_markdown",
    "forbid_deps", "allowed_deps", "api_prefixes",
}

_LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$")
_SLUG_TRANS = str.maketrans({
    "ı": "i", "İ": "i", "ß": "ss",
    "æ": "ae", "Æ": "ae", "œ": "oe", "Œ": "oe",
    "ø": "o", "Ø": "o", "ł": "l", "Ł": "l",
    "đ": "d", "Đ": "d", "þ": "th", "Þ": "th",
})


class ConfigError(ValueError):
    """Raised for an invalid ``mindmap.config.json``."""


def _legacy_slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(text).lower().replace("ı", "i")).strip("_")
    return slug or "module"


def slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", str(text).translate(_SLUG_TRANS))
    ascii_text = "".join(ch for ch in norm if not unicodedata.combining(ch)).lower()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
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
    unexclude_dirs: set[str] = field(default_factory=set)
    respect_gitignore: bool = False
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
    max_auto_module_files: int = 40
    include_tests: bool = False
    test_patterns: list[str] = field(default_factory=list)
    architecture_spec: str = ""
    outline_markdown: str = ""
    forbid_deps: dict[str, list[str]] = field(default_factory=dict)
    allowed_deps: dict[str, list[str]] = field(default_factory=dict)
    api_prefixes: list[str] = field(default_factory=list)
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


def _apply_exclude_dirs(cfg: Config, raw: dict[str, Any]) -> None:
    if "exclude_dirs" in raw:
        if not isinstance(raw["exclude_dirs"], list):
            raise ConfigError("exclude_dirs: expected a list of directory names")
        for item in raw["exclude_dirs"]:
            name = str(item).strip()
            if not name:
                continue
            if name.startswith("!") and len(name) > 1:
                cfg.exclude_dirs.discard(name[1:])
                cfg.unexclude_dirs.add(name[1:])
            else:
                cfg.exclude_dirs.add(name)
    if "unexclude_dirs" in raw:
        if not isinstance(raw["unexclude_dirs"], list) or not all(
            isinstance(v, str) and v.strip() for v in raw["unexclude_dirs"]
        ):
            raise ConfigError("unexclude_dirs: expected a list of non-empty directory names")
        cfg.unexclude_dirs |= {v.strip() for v in raw["unexclude_dirs"]}
        cfg.exclude_dirs -= cfg.unexclude_dirs


def _apply_list_fields(cfg: Config, root: Path, raw: dict[str, Any]) -> None:
    if "include" in raw:
        cfg.include = [_safe_relative(root, v, "include") for v in raw["include"]]
    for bool_key in ("include_tests", "respect_gitignore"):
        if bool_key in raw:
            if not isinstance(raw[bool_key], bool):
                raise ConfigError(f"{bool_key}: expected a boolean")
            setattr(cfg, bool_key, raw[bool_key])
    if "test_patterns" in raw:
        if not isinstance(raw["test_patterns"], list) or not all(
            isinstance(v, str) and v.strip() for v in raw["test_patterns"]
        ):
            raise ConfigError("test_patterns: expected a list of glob patterns")
        cfg.test_patterns = [v.strip().replace("\\", "/") for v in raw["test_patterns"]]
    if "extensions" in raw:
        cfg.extensions = {("." + str(e).lstrip(".")).lower() for e in raw["extensions"]}
    if "schema_files" in raw:
        cfg.schema_files = [_safe_relative(root, v, "schema_files") for v in raw["schema_files"]]
    if "common_rules" in raw:
        if not isinstance(raw["common_rules"], list) or not all(isinstance(r, str) for r in raw["common_rules"]):
            raise ConfigError("common_rules: expected a list of strings")
        cfg.common_rules = [r.strip() for r in raw["common_rules"] if r.strip()]


def _apply_numeric_and_path_fields(cfg: Config, root: Path, raw: dict[str, Any]) -> None:
    for key in ("max_files_per_module", "max_symbols_per_file", "max_edges", "max_file_kb", "max_hotspots",
                "max_auto_module_files"):
        if key in raw:
            if isinstance(raw[key], bool) or not isinstance(raw[key], int) or raw[key] < 1:
                raise ConfigError(f"{key}: expected a positive integer")
            setattr(cfg, key, raw[key])
    for key in ("architecture_spec", "outline_markdown"):
        if raw.get(key):
            setattr(cfg, key, _safe_relative(root, raw[key], key))


def _apply_modules(cfg: Config, raw_modules: list[Any]) -> None:
    for i, mod in enumerate(raw_modules):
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


def _apply_layers(cfg: Config, raw_layers: list[Any]) -> None:
    for i, layer in enumerate(raw_layers):
        if not isinstance(layer, dict) or not layer.get("name") or not isinstance(layer.get("match"), list):
            raise ConfigError(f"layers[{i}]: needs a 'name' and a 'match' list of glob patterns")
        entry = dict(layer)
        entry.setdefault("id", slugify(str(layer["name"])))
        entry["match"] = [str(g).replace("\\", "/") for g in layer["match"]]
        cfg.layers.append(entry)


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

    _apply_exclude_dirs(cfg, raw)
    _apply_list_fields(cfg, root, raw)
    _apply_numeric_and_path_fields(cfg, root, raw)
    _apply_modules(cfg, raw.get("modules", []))
    _apply_layers(cfg, raw.get("layers", []))
    _apply_arch_rules_and_api(cfg, raw)
    return cfg


def _apply_arch_rules_and_api(cfg: Config, raw: dict[str, Any]) -> None:
    known_targets = (
        {m["id"] for m in cfg.modules}
        | {ly["id"] for ly in cfg.layers}
        | {"presentation", "application", "domain", "persistence", "tooling"}
    )

    def _parse_dep_rules(key: str) -> dict[str, list[str]]:
        val = raw.get(key)
        if val is None:
            return {}
        rules: dict[str, list[str]] = {}
        if isinstance(val, dict):
            items = list(val.items())
        elif isinstance(val, list):
            grouped: dict[str, list[str]] = {}
            for idx, entry in enumerate(val):
                if not isinstance(entry, dict) or not entry.get("from") or not entry.get("to"):
                    raise ConfigError(f"{key}[{idx}]: expected {{'from': ..., 'to': ...}}")
                grouped.setdefault(str(entry["from"]), []).append(str(entry["to"]))
            items = list(grouped.items())
        else:
            raise ConfigError(f"{key}: expected an object mapping source module/layer to target list")
        for src_raw, dsts_raw in items:
            src_id = str(src_raw).strip()
            if src_id not in known_targets:
                raise ConfigError(f"{key}: unknown module or layer '{src_id}'")
            if isinstance(dsts_raw, str):
                dst_list = [dsts_raw.strip()]
            elif isinstance(dsts_raw, list) and all(isinstance(d, str) and d.strip() for d in dsts_raw):
                dst_list = [d.strip() for d in dsts_raw]
            else:
                raise ConfigError(f"{key}.{src_id}: expected a list of target module/layer IDs")
            for dst_id in dst_list:
                if dst_id not in known_targets:
                    raise ConfigError(f"{key}.{src_id}: unknown module or layer '{dst_id}'")
            rules[src_id] = list(dict.fromkeys(dst_list))
        return rules

    cfg.forbid_deps = _parse_dep_rules("forbid_deps")
    cfg.allowed_deps = _parse_dep_rules("allowed_deps")
    if "api_prefixes" in raw:
        ap = raw["api_prefixes"]
        if not isinstance(ap, list) or not all(isinstance(v, str) and v.strip() for v in ap):
            raise ConfigError("api_prefixes: expected a list of non-empty URL prefix strings")
        cfg.api_prefixes = ["/" + v.strip().lstrip("/") for v in ap]
