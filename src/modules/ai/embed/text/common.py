"""Shared embed-text helpers: skip empty, labels, canonical, truncate."""

from __future__ import annotations

# BGE-M3 ~512 tokens; ~4 chars/token → keep a buffer.
MAX_EMBED_CHARS = 1800


def clean(value: object | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def join_header(parts: list[str], sep: str = ' | ') -> str:
    return sep.join(p for p in parts if p)


def labeled(label: str, value: object | None) -> str | None:
    text = clean(value)
    if text is None:
        return None
    return f'{label}: {text}'


def join_csv(items: list[object] | tuple[object, ...] | None) -> str | None:
    if not items:
        return None
    parts = [c for item in items if (c := clean(item)) is not None]
    if not parts:
        return None
    return ', '.join(parts)


def skill_label(name: str | None, canonical: str | None = None) -> str | None:
    raw = clean(name)
    canon = clean(canonical)
    if canon and raw and canon.lower() != raw.lower():
        return f'{canon} ({raw})'
    return canon or raw


def truncate_embed_text(text: str, max_chars: int = MAX_EMBED_CHARS) -> str:
    stripped = text.strip()
    if len(stripped) <= max_chars:
        return stripped
    cut = stripped[:max_chars]
    for sep in ('. ', '.\n', '\n'):
        idx = cut.rfind(sep)
        if idx >= max_chars // 2:
            return cut[: idx + len(sep.rstrip())].strip()
    space = cut.rfind(' ')
    if space > max_chars // 3:
        return cut[:space].rstrip() + '…'
    return cut.rstrip() + '…'


def finish(lines: list[str | None]) -> str | None:
    kept = [line.strip() for line in lines if line and str(line).strip()]
    if not kept:
        return None
    return truncate_embed_text('\n'.join(kept))
