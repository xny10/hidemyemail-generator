import json
import urllib.parse
from typing import Iterable, List, Mapping, Optional, Tuple


def _pairs_to_header(pairs: Iterable[Tuple[str, str]]) -> str:
    """Joins ``(name, value)`` cookie pairs into a single ``Cookie`` header value."""
    parts: List[str] = []
    for name, value in pairs:
        if name is None:
            continue
        name = str(name).strip()
        if not name:
            continue
        value = "" if value is None else str(value)
        parts.append(f"{name}={value}")
    return "; ".join(parts)


def _parse_json_cookies(data: object) -> str:
    """Converts a parsed JSON cookie payload into a ``Cookie`` header string.

    Supports two common shapes:

    1. A list of cookie objects (the format exported by extensions such as
       EditThisCookie or Cookie-Editor), where each entry has at least
       ``name`` and ``value`` keys.
    2. A flat object mapping cookie names directly to their values.
    """
    if isinstance(data, list):
        pairs: List[Tuple[str, str]] = []
        for entry in data:
            if not isinstance(entry, Mapping):
                raise ValueError(
                    "Each cookie entry in a JSON array must be an object with 'name' and 'value' keys"
                )
            if "name" not in entry:
                raise ValueError("Cookie entry is missing the required 'name' key")
            pairs.append((entry["name"], entry.get("value", "")))
        return _pairs_to_header(pairs)

    if isinstance(data, Mapping):
        return _pairs_to_header(data.items())

    raise ValueError(
        "Unsupported JSON cookie format: expected an array of cookie objects or a name/value object"
    )


def parse_cookie_string(raw: str) -> str:
    """Parses a raw cookie payload (JSON or plain string) into a ``Cookie`` header.

    The input may be:

    * A JSON array of cookie objects (EditThisCookie / Cookie-Editor export).
    * A JSON object mapping cookie names to values.
    * A plain ``name=value;name2=value2`` string (the legacy ``cookie.txt`` format).
    """
    text = (raw or "").strip()
    if not text:
        return ""

    if text[0] in "[{":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Failed to parse cookie JSON: {exc}") from exc
        return _parse_json_cookies(data)

    # Legacy plain-text format. Normalise the separator so the resulting
    # header always uses "; " between pairs.
    pairs = []
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "=" not in chunk:
            # Skip malformed segments rather than raising so that the
            # legacy behaviour stays permissive.
            continue
        name, value = chunk.split("=", 1)
        pairs.append((name.strip(), value.strip()))
    return _pairs_to_header(pairs)


def _split_header(header: str) -> List[Tuple[str, str]]:
    """Splits a ``name=value; name2=value2`` cookie header back into pairs."""
    pairs: List[Tuple[str, str]] = []
    for chunk in header.split(";"):
        chunk = chunk.strip()
        if not chunk or "=" not in chunk:
            continue
        name, value = chunk.split("=", 1)
        pairs.append((name.strip(), value.strip()))
    return pairs


def extract_dsid(cookie_header: str) -> Optional[str]:
    """Best-effort extraction of the iCloud DSID from a cookie header.

    iCloud's ``X-APPLE-WEBAUTH-USER`` cookie value typically encodes a
    colon-separated record such as ``v=2:s=...:o=...:d=DSID:e=...`` (often
    URL-encoded and wrapped in double quotes). We try to recover the ``d=``
    field. Returns ``None`` if the cookie is missing or doesn't contain a DSID.
    """
    if not cookie_header:
        return None
    for name, value in _split_header(cookie_header):
        if name.upper() != "X-APPLE-WEBAUTH-USER":
            continue
        decoded = value.strip().strip('"')
        try:
            decoded = urllib.parse.unquote(decoded)
        except (TypeError, ValueError):
            pass
        for segment in decoded.split(":"):
            segment = segment.strip()
            if segment.startswith("d=") and len(segment) > 2:
                dsid = segment[2:].strip()
                if dsid:
                    return dsid
    return None


def extract_client_id(cookie_header: str) -> Optional[str]:
    """Best-effort extraction of the iCloud web ``clientId`` from a cookie header.

    iCloud sets a session keybag cookie whose name embeds the X-Apple-Web-ID:
    ``X_APPLE_WEB_KB-<WEB_ID>=...``. The same Web-ID is what the iCloud HME
    endpoints expect as the ``clientId`` query parameter. Some accounts also
    expose it as a top-level ``X-APPLE-WEB-ID`` cookie — we try that first
    and fall back to the keybag cookie name otherwise.
    """
    if not cookie_header:
        return None

    keybag_candidate: Optional[str] = None
    for name, value in _split_header(cookie_header):
        upper = name.upper()
        if upper == "X-APPLE-WEB-ID":
            stripped = value.strip().strip('"')
            if stripped:
                return stripped
        elif upper.startswith("X_APPLE_WEB_KB-"):
            suffix = name[len("X_APPLE_WEB_KB-") :].strip()
            if suffix and keybag_candidate is None:
                keybag_candidate = suffix
    return keybag_candidate


def load_cookie_file(path: str) -> str:
    """Loads cookies from ``path`` and returns a ready-to-use ``Cookie`` header.

    Lines starting with ``//`` are treated as comments and ignored when the
    file is plain text. JSON files (``.json``) must contain valid JSON.
    """
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()

    if path.lower().endswith(".json"):
        text = raw.strip()
        if not text:
            return ""
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Failed to parse cookie JSON: {exc}") from exc
        return _parse_json_cookies(data)

    # Strip ``//`` comment lines for backwards compatibility with the
    # original ``cookie.txt`` format.
    cleaned_lines = [line for line in raw.splitlines() if not line.lstrip().startswith("//")]
    cleaned = "\n".join(cleaned_lines).strip()
    return parse_cookie_string(cleaned)
