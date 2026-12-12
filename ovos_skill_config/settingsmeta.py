"""Build schema-driven forms from a skill's settingsmeta (Mycroft/OVOS format).

Newer ovos-workshop copies settingsmeta next to settings.json; older OVOS never
does, so every caller must treat "no meta" as the normal, unchanged path.
Only JSON is read: no YAML parser is a dependency of this tool.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

META_FILENAME = "settingsmeta.json"

# settingsmeta field type -> input kind rendered by the template
INPUT_KINDS = {
    "text": "text",
    "email": "email",
    "password": "password",
    "number": "number",
    "checkbox": "checkbox",
    "select": "select",
    "label": "label",
}
FALLBACK_INPUT = "text"
TRUTHY_CHECKBOX = (True, "true", "True", "1", 1)


def load_settingsmeta(settings_dir: Path) -> Optional[Dict]:
    """Read settingsmeta.json beside settings.json; None if absent or invalid."""
    meta_path = settings_dir / META_FILENAME
    if not meta_path.is_file():
        return None
    try:
        meta = json.loads(meta_path.read_text())
    except (OSError, ValueError) as exc:
        print(f"Ignoring unreadable {meta_path}: {exc}")
        return None
    return meta if isinstance(meta, dict) else None


def _parse_options(raw: Any) -> List[Dict[str, str]]:
    """Parse Mycroft select options: "Label A|value_a;Label B|value_b"."""
    if not isinstance(raw, str):
        return []
    options = []
    for item in raw.split(";"):
        if not item.strip():
            continue
        label, separator, value = item.partition("|")
        options.append({"label": label, "value": value if separator else label})
    return options


def _coerce(kind: str, value: Any) -> Any:
    if kind == "checkbox":
        return value in TRUTHY_CHECKBOX
    if kind == "number" and isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            try:
                return float(value)
            except ValueError:
                return value
    return value


def _build_field(field: Dict, settings: Dict) -> Dict[str, Any]:
    kind = INPUT_KINDS.get(str(field.get("type", "")).lower(), FALLBACK_INPUT)
    name = field.get("name")
    label = field.get("label") or name or ""
    if kind == "label" or not isinstance(name, str):
        return {"name": None, "label": label, "input": "label"}
    value = settings.get(name, field.get("value", ""))
    return {
        "name": name,
        "label": label,
        "input": kind,
        "value": _coerce(kind, value),
        "options": _parse_options(field.get("options")),
    }


def build_form(
    meta: Optional[Dict], settings: Dict
) -> Tuple[List[Dict[str, Any]], Dict]:
    """Return (sections, extra_settings).

    sections: meta sections with fields resolved against current settings.
    extra_settings: settings keys the meta does not describe, in file order.
    With no meta, sections is empty and every setting is "extra" (today's UI).
    """
    if not meta:
        return [], settings
    body = meta.get("skillMetadata", meta)
    sections_raw = body.get("sections") if isinstance(body, dict) else None
    sections = []
    described = set()
    for section in sections_raw or []:
        if not isinstance(section, dict):
            continue
        fields = [
            _build_field(f, settings)
            for f in section.get("fields") or []
            if isinstance(f, dict)
        ]
        described.update(f["name"] for f in fields if f["name"])
        sections.append({"name": section.get("name", ""), "fields": fields})
    extras = {k: v for k, v in settings.items() if k not in described}
    return sections, extras
