"""Guess from the browser's User-Agent header whether the visitor uses a touch device.

The server never sees the screen, only the request headers, so this is a
best guess. Known gap: iPads with Safari's default "desktop website" setting
report themselves as a Mac and get the desktop behaviour.
"""

import re

TOUCH_PATTERN = re.compile(r"iPhone|iPad|iPod|Android|Mobi|Tablet|Silk|Kindle", re.IGNORECASE)
PHONE_PATTERN = re.compile(r"iPhone|iPod|Android.*Mobile|Windows Phone|Mobi", re.IGNORECASE)


def detect_device(headers) -> tuple[bool, bool]:
    """Return (touch, phone) for the request headers (e.g. st.context.headers)."""
    user_agent = headers.get("User-Agent", "") or ""
    # Chromium browsers also send this client hint: "?1" means a phone.
    mobile_hint = headers.get("Sec-CH-UA-Mobile", "") == "?1"
    phone = mobile_hint or bool(PHONE_PATTERN.search(user_agent))
    touch = phone or bool(TOUCH_PATTERN.search(user_agent))
    return touch, phone
