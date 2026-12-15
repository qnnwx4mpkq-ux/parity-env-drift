"""Core .env / dotenv parsing and drift detection engine.

Zero third-party dependencies.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

SEVERITY_ERROR = "error"
SEVERITY_INFO = "info"

# KEY=VALUE, with optional `export` prefix, optional quotes, optional inline comment.
_LINE_RE = re.compile(
    r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$"
)
_QUOTED_RE = re.compile(r"^([\"'])(.*)\1$")

# Keys whose values are treated as sensitive and never printed in plain text.
_SECRET_KEY_RE = re.compile(r"(?i)(?:pass|secret|token|key|cred|auth|pwd|private)")


@dataclass(frozen=True)
class EnvVar:
    key: str
    value: str

    @property
    def is_secret(self) -> bool:
        return bool(_SECRET_KEY_RE.search(self.key))

    def display_value(self) -> str:
        """Return a value safe to print (hashed for secrets)."""
        if self.is_secret:
            digest = hashlib.sha256(self.value.encode("utf-8")).hexdigest()[:8]
            return f"<redacted sha256:{digest}>"
        return self.value


def parse_dotenv(text: str) -> Dict[str, str]:
    """Parse dotenv-formatted text into a key -> value mapping."""
    result: Dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = _LINE_RE.match(line)
        if not m:
            continue
        key, value = m.group(1), m.group(2)
        # Strip inline comments only for unquoted values.
        q = _QUOTED_RE.match(value)
        if q:
            value = q.group(2)
        else:
            value = re.sub(r"\s+#.*$", "", value).strip()
        result[key] = value
    return result


def load_env(path: Path) -> Dict[str, str]:
    return parse_dotenv(path.read_text(encoding="utf-8", errors="ignore"))


@dataclass(frozen=True)
class Change:
    code: str
    severity: str
    key: str
    message: str


def compare(baseline: Dict[str, str], candidate: Dict[str, str]) -> List[Change]:
    """Detect configuration drift from *baseline* to *candidate*."""
    changes: List[Change] = []
    base_keys, cand_keys = set(baseline), set(candidate)

    for key in sorted(base_keys - cand_keys):
        changes.append(
            Change("KEY_REMOVED", SEVERITY_ERROR, key,
                   "Key present in baseline is missing in candidate")
        )
    for key in sorted(cand_keys - base_keys):
        changes.append(
            Change("KEY_ADDED", SEVERITY_INFO, key,
                   "New key added in candidate")
        )
    for key in sorted(base_keys & cand_keys):
        if baseline[key] != candidate[key]:
            changes.append(
                Change("VALUE_CHANGED", SEVERITY_ERROR, key,
                       "Value changed between environments")
            )
    return changes


def check_required(env: Dict[str, str], required: List[str]) -> List[Change]:
    """Return an error Change for each required key missing from *env*."""
    return [
        Change("REQUIRED_KEY_MISSING", SEVERITY_ERROR, key,
               "Required key is not defined")
        for key in required
        if key not in env
    ]


def parse_required(text: str) -> List[str]:
    """Parse a newline-separated list of required key names."""
    return [line.strip() for line in text.splitlines()
            if line.strip() and not line.strip().startswith("#")]


# ---- Reporting -----------------------------------------------------------

def render_text(
    changes: List[Change],
    baseline: Dict[str, str],
    candidate: Dict[str, str],
) -> str:
    if not changes:
        return "Parity: no configuration drift detected."
    errors = sum(1 for c in changes if c.severity == SEVERITY_ERROR)
    infos = len(changes) - errors
    lines = [
        "Parity Environment Drift Report",
        "=" * 48,
        f"{len(changes)} change(s): error={errors} | info={infos}",
        "",
    ]
    for c in changes:
        mark = "x" if c.severity == SEVERITY_ERROR else "+"
        lines.append(f"[{mark}] {c.code}  {c.key}")
        lines.append(f"      {c.message}")
        if c.code == "VALUE_CHANGED":
            b, d = EnvVar(c.key, baseline[c.key]), EnvVar(c.key, candidate[c.key])
            lines.append(f"      baseline:  {b.display_value()}")
            lines.append(f"      candidate: {d.display_value()}")
    return "\n".join(lines)


def render_json(
    changes: List[Change],
    baseline: Dict[str, str],
    candidate: Dict[str, str],
) -> str:
    import json

    payload = []
    for c in changes:
        entry = {"code": c.code, "severity": c.severity, "key": c.key, "message": c.message}
        if c.code == "VALUE_CHANGED":
            entry["baseline_value"] = EnvVar(c.key, baseline[c.key]).display_value()
            entry["candidate_value"] = EnvVar(c.key, candidate[c.key]).display_value()
        payload.append(entry)
    return json.dumps(payload, indent=2, ensure_ascii=False)
