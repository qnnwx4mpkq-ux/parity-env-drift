"""Parity — environment configuration drift detector."""

from .core import (
    Change,
    EnvVar,
    check_required,
    compare,
    load_env,
    parse_dotenv,
    render_json,
    render_text,
)

__version__ = "0.1.0"

__all__ = [
    "Change", "EnvVar", "check_required", "compare", "load_env",
    "parse_dotenv", "render_json", "render_text",
]
