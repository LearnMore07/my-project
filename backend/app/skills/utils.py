from __future__ import annotations

import json
import os
import re
import string
import sys
from datetime import datetime, timezone
from typing import Any


def _as_bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _normalize_content(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts).strip()
    return str(content).strip()


def _safe_console_print(value: Any = "") -> None:
    try:
        print(value)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        safe_text = str(value).encode(encoding, errors="replace").decode(encoding, errors="replace")
        print(safe_text)


def _log_llm_io(prompt: str, response: str, error: str = "") -> None:
    _safe_console_print("\n" + "="*40)
    _safe_console_print(">>> LLM REQUEST >>>")
    _safe_console_print(prompt)
    _safe_console_print("<<< LLM RESPONSE <<<")
    _safe_console_print(response)
    if error:
        _safe_console_print(f"!!! LLM ERROR !!!\n{error}")
    _safe_console_print("="*40 + "\n")
    
    path = os.getenv("LLM_DEBUG_FILE", "llm_debug.log")
    ts = datetime.now(timezone.utc).isoformat()
    lines = [
        f"[{ts}]",
        "=== PROMPT ===",
        prompt,
        "=== RESPONSE ===",
        response,
    ]
    if error:
        lines += ["=== ERROR ===", error]
    lines += ["", ""]
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines))
    except Exception:
        pass

def llm_text(llm: Any, prompt: str) -> str:
    if llm is None:
        return ""
    try:
        resp = llm.invoke([{"role": "user", "content": prompt}])
        text = _normalize_content(getattr(resp, "content", "") or "")
        _log_llm_io(prompt, text)
        return text
    except Exception as exc:
        _log_llm_io(prompt, "", str(exc))
        return ""


def llm_text_stream(llm: Any, prompt: str, on_chunk: Any = None) -> str:
    if llm is None:
        return ""
    callback = on_chunk if callable(on_chunk) else None
    messages = [{"role": "user", "content": prompt}]
    stream = getattr(llm, "stream", None)
    if callable(stream):
        pieces: list[str] = []
        try:
            for item in stream(messages):
                text = _normalize_content(getattr(item, "content", item))
                if not text:
                    continue
                pieces.append(text)
                if callback is not None:
                    callback(text)
            merged = "".join(pieces).strip()
            _log_llm_io(prompt, merged)
            return merged
        except Exception as exc:
            _log_llm_io(prompt, "", str(exc))
    text = llm_text(llm, prompt)
    if callback is not None and text:
        callback(text)
    return text


class ReplyDraftDeltaParser:
    _KEY_PATTERN = re.compile(r'"reply_draft"\s*:\s*"')

    def __init__(self) -> None:
        self._buffer = ""
        self._value_start: int | None = None
        self._cursor = 0
        self._closed = False
        self._escape = False
        self._unicode_digits: str | None = None

    def _trim(self) -> None:
        if self._value_start is None:
            if len(self._buffer) > 4096:
                self._buffer = self._buffer[-1024:]
            return
        if self._closed:
            return
        if self._cursor > 4096:
            trim_to = self._cursor - 1024
            self._buffer = self._buffer[trim_to:]
            self._cursor -= trim_to
            self._value_start -= trim_to

    def feed(self, chunk: str) -> list[str]:
        if not chunk or self._closed:
            return []
        self._buffer += chunk

        if self._value_start is None:
            matched = self._KEY_PATTERN.search(self._buffer)
            if not matched:
                self._trim()
                return []
            self._value_start = matched.end()
            self._cursor = self._value_start

        out: list[str] = []
        while self._cursor < len(self._buffer) and not self._closed:
            ch = self._buffer[self._cursor]
            self._cursor += 1

            if self._unicode_digits is not None:
                if ch in string.hexdigits:
                    self._unicode_digits += ch
                    if len(self._unicode_digits) == 4:
                        try:
                            out.append(chr(int(self._unicode_digits, 16)))
                        except Exception:
                            pass
                        self._unicode_digits = None
                    continue
                self._unicode_digits = None
                out.append(ch)
                continue

            if self._escape:
                self._escape = False
                if ch == "u":
                    self._unicode_digits = ""
                    continue
                mapping = {
                    '"': '"',
                    "\\": "\\",
                    "/": "/",
                    "b": "\b",
                    "f": "\f",
                    "n": "\n",
                    "r": "\r",
                    "t": "\t",
                }
                out.append(mapping.get(ch, ch))
                continue

            if ch == "\\":
                self._escape = True
                continue
            if ch == '"':
                self._closed = True
                break
            out.append(ch)

        self._trim()
        if not out:
            return []
        return ["".join(out)]


def parse_json_block(text: str) -> dict[str, Any] | None:
    raw = (text or "").strip()
    if not raw:
        return None
    # Fast path.
    try:
        value = json.loads(raw)
        return value if isinstance(value, dict) else None
    except Exception:
        pass

    # Fallback: extract first JSON object from markdown/code fences.
    match = re.search(r"\{[\s\S]*\}", raw)
    if not match:
        return None
    try:
        value = json.loads(match.group(0))
        return value if isinstance(value, dict) else None
    except Exception:
        return None


def as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "on"}:
            return True
        if lowered in {"0", "false", "no", "off"}:
            return False
    return default


def as_text(value: Any, default: str = "") -> str:
    if isinstance(value, str):
        return value.strip()
    if value is None:
        return default
    return str(value).strip()
