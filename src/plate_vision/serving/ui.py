import html
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Final

DEFAULT_UI_COUNTRY_CODES: Final[tuple[str, ...]] = (
    "TR",
    "DE",
    "GB",
    "FR",
    "IT",
    "ES",
    "NL",
    "US",
)

_TEMPLATES_DIR: Final[Path] = Path(__file__).resolve().parent / "templates"


@lru_cache(maxsize=1)
def _load_scanner_templates() -> tuple[str, str, str]:
    html_tpl = (_TEMPLATES_DIR / "scanner.html").read_text(encoding="utf-8")
    css_text = (_TEMPLATES_DIR / "scanner.css").read_text(encoding="utf-8")
    js_text = (_TEMPLATES_DIR / "scanner.js").read_text(encoding="utf-8")
    return html_tpl, css_text, js_text


def _render_country_options(country_codes: Sequence[str]) -> str:
    lines = ['<option value="">AUTO (Multi-Country)</option>']
    has_tr = any(code.upper() == "TR" for code in country_codes)
    for idx, raw_code in enumerate(country_codes):
        code = html.escape(raw_code.strip().upper(), quote=True)
        if not code:
            continue
        is_selected = code == "TR" or (not has_tr and idx == 0)
        selected_attr = " selected" if is_selected else ""
        lines.append(f'<option value="{code}"{selected_attr}>{code}</option>')
    return "\n            ".join(lines)


def render_scanner_html(
    title: str = "Plate-Vision Scanner",
    version: str = "0.1.0",
    country_codes: Sequence[str] | None = None,
) -> str:
    safe_title = html.escape(title, quote=True)
    safe_version = html.escape(version, quote=True)
    codes = (
        tuple(country_codes)
        if country_codes is not None and len(country_codes) > 0
        else DEFAULT_UI_COUNTRY_CODES
    )
    options_html = _render_country_options(codes)
    html_tpl, css_text, js_text = _load_scanner_templates()

    return (
        html_tpl.replace("__TITLE__", safe_title)
        .replace("__VERSION__", safe_version)
        .replace("__COUNTRY_OPTIONS__", options_html)
        .replace("__STYLES__", css_text)
        .replace("__SCRIPT__", js_text)
    )


__all__ = [
    "DEFAULT_UI_COUNTRY_CODES",
    "render_scanner_html",
]
