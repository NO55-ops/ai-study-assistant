"""Static guards against undisclosed telemetry.

The production HTML shipped an Emergent remote script and a PostHog
session-recording initialiser pointed at ``ap.emergent.sh``. For an app used by
minors that recorded study sessions to a third party with no policy or consent.

These tests fail if the integration (or a successor with the same shape) comes
back through the page shell, the sources, or a built bundle.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"

# Tokens that only appear if the removed integration is reintroduced.
FORBIDDEN_TOKENS = (
    "posthog",
    "emergent.sh",
    "assets.emergent",
    "session_recording",
    "phc_",
)


def test_the_page_shell_has_no_analytics_or_remote_scripts():
    html = (FRONTEND / "public" / "index.html").read_text(encoding="utf-8").lower()

    for token in FORBIDDEN_TOKENS:
        assert token not in html, f"index.html still references {token}"


def test_the_page_shell_loads_only_local_scripts():
    html = (FRONTEND / "public" / "index.html").read_text(encoding="utf-8")

    for src in re.findall(r"<script[^>]+src=[\"']([^\"']+)[\"']", html):
        assert not src.startswith(("http://", "https://", "//")), (
            f"index.html loads a third-party script: {src}"
        )


def test_no_frontend_source_references_the_removed_integration():
    offenders = []
    for path in list((FRONTEND / "src").rglob("*")) + list((FRONTEND / "public").rglob("*")):
        if not path.is_file() or path.suffix not in {".js", ".jsx", ".html", ".json", ".css"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore").lower()
        if any(token in text for token in FORBIDDEN_TOKENS):
            offenders.append(str(path.relative_to(ROOT)))

    assert offenders == []


def test_a_built_bundle_is_clean_when_one_is_present():
    build = FRONTEND / "build"
    index = build / "index.html"
    if not index.exists():
        pytest.skip("no production build present; run `npm run build` in frontend/ first")

    assert "posthog" not in index.read_text(encoding="utf-8", errors="ignore").lower()

    for bundle in (build / "static" / "js").glob("*.js"):
        text = bundle.read_text(encoding="utf-8", errors="ignore").lower()
        for token in ("posthog", "ap.emergent.sh", "assets.emergent"):
            assert token not in text, f"{bundle.name} still references {token}"
