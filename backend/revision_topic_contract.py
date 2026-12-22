"""Canonical revision-topic identity shared with the database.

The contract is deliberately explicit so Python and PostgreSQL can enforce the
same rule without relying on locale or Unicode tables.

Supported topic identity contract
---------------------------------
1. Source value: use ``topic_key`` when it is a non-empty string; otherwise use
   ``topic``; otherwise use the empty string.
2. Collapse every run of these ASCII whitespace characters to one ASCII space:
   space (U+0020), tab (U+0009), line feed (U+000A), carriage return (U+000D),
   form feed (U+000C), vertical tab (U+000B). Other whitespace characters, such
   as no-break space, are ordinary characters.
3. Trim leading and trailing ASCII spaces.
4. Lowercase only ASCII letters A-Z. All other characters are unchanged.
   This avoids PostgreSQL ``lower()`` differences between locales.
5. Keep the first 120 characters (Unicode code points).

Empty, whitespace-only and missing topics all map to the empty string. The
database stores the empty string (not NULL) in the unique expression, so two
empty identities cannot both be active at the same time.

The PostgreSQL implementation lives in
``migrations/20261215_009_revision_topic_identity.sql`` and must match this
module step for step. Shared test vectors are in
``tests/topic_identity_vectors.py``.
"""
from __future__ import annotations

import re
from typing import Any

TOPIC_KEY_MAX_LENGTH = 120
_ASCII_WHITESPACE = " \t\n\r\f\v"
_ASCII_WHITESPACE_RUN = re.compile(r"[ \t\n\r\f\v]+")
_ASCII_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_ASCII_LOWER = "abcdefghijklmnopqrstuvwxyz"
_ASCII_LOWER_TABLE = str.maketrans(_ASCII_UPPER, _ASCII_LOWER)


def clean_topic(topic: Any) -> str:
    """Display form: collapse ASCII whitespace, trim, limit to 120 chars."""
    text = _ASCII_WHITESPACE_RUN.sub(" ", str(topic or "")).strip(_ASCII_WHITESPACE)
    return text[:TOPIC_KEY_MAX_LENGTH]


def topic_identity(topic_key: Any = None, topic: Any = None) -> str:
    """Return the canonical identity used for uniqueness and session lookup."""
    key_text = "" if topic_key is None else str(topic_key)
    topic_text = "" if topic is None else str(topic)
    source = key_text if key_text != "" else topic_text
    collapsed = _ASCII_WHITESPACE_RUN.sub(" ", source).strip(_ASCII_WHITESPACE)
    lowered = collapsed.translate(_ASCII_LOWER_TABLE)
    return lowered[:TOPIC_KEY_MAX_LENGTH]
