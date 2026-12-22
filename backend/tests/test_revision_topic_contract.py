"""Python side of the shared revision-topic identity contract."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from topic_identity_vectors import TOPIC_IDENTITY_VECTORS  # noqa: E402
import revision_topic_contract  # noqa: E402


def test_python_contract_matches_shared_vectors():
    for key, topic, expected in TOPIC_IDENTITY_VECTORS:
        assert revision_topic_contract.topic_identity(key, topic) == expected


def test_display_clean_keeps_case_and_collapses_ascii_whitespace():
    assert revision_topic_contract.clean_topic("  Linear \t Algebra  ") == "Linear Algebra"
    assert revision_topic_contract.clean_topic("A" * 130) == "A" * 120


def test_empty_key_falls_back_to_topic_but_whitespace_key_does_not():
    assert revision_topic_contract.topic_identity("", "Algebra") == "algebra"
    assert revision_topic_contract.topic_identity("   ", "Algebra") == ""
    assert revision_topic_contract.topic_identity(None, "ÜBER") == "Über"
