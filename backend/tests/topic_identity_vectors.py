"""Shared canonical topic-identity vectors for Python and PostgreSQL tests.

Each entry is (topic_key, topic, expected_identity).
"""
TOPIC_IDENTITY_VECTORS = [
    ("Linear Algebra", None, "linear algebra"),
    ("linear algebra", None, "linear algebra"),
    (" Linear Algebra ", None, "linear algebra"),
    ("Linear  Algebra", None, "linear algebra"),
    ("\tLinear\n Algebra\r\n", None, "linear algebra"),
    ("Linear\fAlgebra", None, "linear algebra"),
    ("Linear\vAlgebra", None, "linear algebra"),
    ("", " Linear\tAlgebra ", "linear algebra"),
    (None, "Linear  Algebra", "linear algebra"),
    ("", "", ""),
    (None, None, ""),
    ("   ", "Fallback topic", ""),
    (None, " \t\n\r\f\v ", ""),
    (None, "Topic", "topic"),
    ("Topic", "Ignored topic", "topic"),
    ("A" * 130, None, "a" * 120),
    (None, "A" * 130, "a" * 120),
    ("ÜBER", None, "Über"),
    ("Straße", None, "straße"),
    ("Linear\u00a0Algebra", None, "linear\u00a0algebra"),
]
