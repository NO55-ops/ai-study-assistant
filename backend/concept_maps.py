"""Concept-map validation and normalisation.

The AI returns a loose JSON object. Everything that reaches the database or the
browser goes through ``normalize_concept_map`` first, so the renderer can trust
its input: unique node ids, no dangling edges, no self-loops, no empty labels and
no vague "related to" edges.

Document evidence is verified here against the real extracted text of the
source document. A quotation is kept as document evidence only when it matches
that text after safe formatting normalisation. Anything else is downgraded to
an AI explanation with no evidence, so the model cannot label its own output as
document evidence.

No database, HTTP or model calls live here.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional

MAX_SECTIONS = 12
MAX_NODES_PER_SECTION = 30
MAX_EDGES_PER_SECTION = 60
MAX_LABEL_LENGTH = 90
MAX_DESCRIPTION_LENGTH = 600
MAX_EVIDENCE_LENGTH = 400
MAX_RELATION_LENGTH = 40
MIN_SECTIONS = 1
# A quotation needs a minimum amount of real text before it can count as
# evidence. This stops a one-letter or punctuation-only string from matching
# almost any document.
MIN_EVIDENCE_ALNUM_CHARS = 3

NODE_KINDS = {"concept", "definition", "example", "formula", "process", "fact"}
SOURCE_VALUES = {"document", "ai"}
GENERIC_RELATIONS = {
    "related",
    "related to",
    "is related to",
    "relates to",
    "associated with",
    "associated",
    "connected to",
    "connection",
    "link",
    "linked to",
    "see also",
    "relates",
}

_SLUG_RE = re.compile(r"[^a-z0-9]+")
# Typographic characters that carry the same meaning as their ASCII form.
# These are formatting differences, not a change of wording.
_TYPOGRAPHIC_MAP = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"',
    "\u2013": "-", "\u2014": "-", "\u2015": "-", "\u2212": "-",
    "\u2026": "...", "\u00a0": " ", "\u2007": " ", "\u202f": " ",
    "\ufeff": "",
})
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.;:!?%\)\]\}])")
_SPACE_AFTER_OPEN = re.compile(r"([\(\[\{])\s+")
_EDGE_PUNCT = " \t.,;:!?\"'()[]{}"


def _text(value: Any, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def _key(value: Any) -> str:
    slug = _SLUG_RE.sub("-", _text(value, 120).lower()).strip("-")
    return slug or "section"


def _unique_key(base: str, used: set) -> str:
    candidate = base
    counter = 2
    while candidate in used:
        candidate = f"{base}-{counter}"
        counter += 1
    used.add(candidate)
    return candidate


def _relation(value: Any) -> str:
    relation = _text(value, MAX_RELATION_LENGTH)
    if not relation:
        return ""
    if relation.lower() in GENERIC_RELATIONS:
        return ""
    return relation


def canonical_text(value: Any) -> str:
    """Normalise formatting only: Unicode form, case, quotes/dashes and spacing.

    Wording, numbers and operators are kept. A changed word or symbol therefore
    does not match. Common formatting differences (curly quotes, en dashes,
    extra spaces, spacing around punctuation) do match.
    """
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.translate(_TYPOGRAPHIC_MAP).casefold()
    text = re.sub(r"\s+", " ", text).strip()
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    text = _SPACE_AFTER_OPEN.sub(r"\1", text)
    return text


def evidence_matches_text(evidence: Any, source_text: Any) -> bool:
    """Return True only when the quotation is present in the source text."""
    quote = canonical_text(evidence)
    source = canonical_text(source_text)
    if not quote or not source:
        return False
    if sum(1 for char in quote if char.isalnum()) < MIN_EVIDENCE_ALNUM_CHARS:
        return False
    if quote in source:
        return True
    # Edge punctuation such as a full stop or quote mark around the excerpt is
    # a formatting choice, not a wording change.
    trimmed = quote.strip(_EDGE_PUNCT)
    if not trimmed or trimmed == quote:
        return False
    if sum(1 for char in trimmed if char.isalnum()) < MIN_EVIDENCE_ALNUM_CHARS:
        return False
    return trimmed in source


def _verified_claim(raw_source: Any, raw_evidence: Any, source_text: Optional[str]):
    """Classify a node or edge and return ``(source, evidence)``.

    The model's own ``source`` label never makes evidence valid. Only a quote
    that matches the supplied source text is kept, and only then is the item
    marked ``document``. Everything else is an AI explanation with no quote.
    """
    evidence = _text(raw_evidence, MAX_EVIDENCE_LENGTH)
    claimed = str(raw_source or "").strip().lower()
    if not evidence or claimed == "ai":
        return "ai", ""
    if source_text and evidence_matches_text(evidence, source_text):
        return "document", evidence
    return "ai", ""


def normalize_section(
    payload: Any,
    *,
    fallback_title: str = "Overview",
    used_keys: Optional[set] = None,
    source_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate one section of a concept map.

    Raises ``ValueError`` when the section has no usable node, because a section
    with nothing to show is a failed generation, not an empty pane.

    ``source_text`` must be the extracted text of the linked document. Without
    it no item can be verified, so all claims become AI explanations.
    """
    if not isinstance(payload, dict):
        raise ValueError("Each concept-map section must be a JSON object.")

    used_keys = used_keys if used_keys is not None else set()
    title = _text(payload.get("title") or payload.get("name") or fallback_title, 120)
    raw_key = _text(payload.get("key") or payload.get("id"), 80)
    key = _unique_key(_key(raw_key or title), used_keys)

    nodes: List[Dict[str, Any]] = []
    by_raw_id: Dict[str, str] = {}
    ids: set = set()
    labels: set = set()

    for index, raw in enumerate(payload.get("nodes") or []):
        if not isinstance(raw, dict):
            continue
        label = _text(raw.get("label") or raw.get("name") or raw.get("title"), MAX_LABEL_LENGTH)
        if not label or label.lower() in labels:
            continue
        node_id = _key(raw.get("id") or label)
        if node_id in ids:
            node_id = _unique_key(f"{node_id}-{index + 1}", ids)
        else:
            ids.add(node_id)
        source, evidence = _verified_claim(raw.get("source"), raw.get("evidence"), source_text)
        kind = str(raw.get("kind") or raw.get("type") or "concept").strip().lower()
        if kind not in NODE_KINDS:
            kind = "concept"
        nodes.append({
            "id": node_id,
            "label": label,
            "description": _text(raw.get("description") or raw.get("summary"), MAX_DESCRIPTION_LENGTH),
            "kind": kind,
            "source": source,
            "evidence": evidence,
            "section": key,
        })
        if len(nodes) >= MAX_NODES_PER_SECTION:
            break
        labels.add(label.lower())
        raw_id = _text(raw.get("id"), 80)
        by_raw_id[node_id] = node_id
        if raw_id:
            by_raw_id[raw_id] = node_id

    if not nodes:
        raise ValueError(f'The concept-map section "{title}" has no usable nodes.')

    edges: List[Dict[str, Any]] = []
    seen_pairs: set = set()
    for raw in payload.get("edges") or []:
        if not isinstance(raw, dict):
            continue
        source_id = by_raw_id.get(_text(raw.get("from") or raw.get("source"), 80))
        target_id = by_raw_id.get(_text(raw.get("to") or raw.get("target"), 80))
        if not source_id or not target_id or source_id == target_id:
            continue
        relation = _relation(raw.get("relation") or raw.get("label") or raw.get("type"))
        if not relation:
            continue
        pair = (source_id, target_id, relation.lower())
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        source, evidence = _verified_claim(raw.get("source"), raw.get("evidence"), source_text)
        edges.append({
            "id": f"{source_id}->{target_id}:{len(edges)}",
            "from": source_id,
            "to": target_id,
            "relation": relation,
            "source": source,
            "evidence": evidence,
        })
        if len(edges) >= MAX_EDGES_PER_SECTION:
            break

    return {
        "key": key,
        "title": title or fallback_title,
        "summary": _text(payload.get("summary") or payload.get("description"), 600),
        "nodes": nodes,
        "edges": edges,
    }


def normalize_concept_map(
    payload: Any,
    *,
    title_hint: str = "Concept map",
    source_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate a whole generated map and return the storable shape."""
    if not isinstance(payload, dict):
        raise ValueError("The concept map must be a JSON object.")

    raw_sections = payload.get("sections")
    if not isinstance(raw_sections, list) or not raw_sections:
        raise ValueError("The concept map did not include any sections.")

    used_keys: set = set()
    sections: List[Dict[str, Any]] = []
    for index, raw in enumerate(raw_sections[:MAX_SECTIONS]):
        if not isinstance(raw, dict):
            continue
        try:
            section = normalize_section(
                raw,
                fallback_title=f"Section {index + 1}",
                used_keys=used_keys,
                source_text=source_text,
            )
        except ValueError:
            # One broken section must not throw away a usable map; the caller
            # reports the drop as a warning.
            continue
        sections.append(section)

    if len(sections) < MIN_SECTIONS:
        raise ValueError("The concept map did not include any usable sections.")

    title = _text(payload.get("title"), 140) or _text(title_hint, 140)
    central = _text(payload.get("central") or payload.get("central_concept"), MAX_LABEL_LENGTH)
    all_labels = {node["label"].lower() for section in sections for node in section["nodes"]}
    if central and central.lower() not in all_labels:
        central = ""

    warnings: List[str] = []
    dropped = len([raw for raw in raw_sections[:MAX_SECTIONS] if isinstance(raw, dict)]) - len(sections)
    if dropped > 0:
        warnings.append(f"Dropped {dropped} section(s) that had no usable nodes.")
    if len(raw_sections) > MAX_SECTIONS:
        warnings.append(f"Kept the first {MAX_SECTIONS} sections.")

    return {
        "title": title,
        "central": central or sections[0]["nodes"][0]["label"],
        "sections": sections,
        "warnings": warnings,
    }


def _preserve_node_ids(old_section: Dict[str, Any], replacement: Dict[str, Any]) -> None:
    """Keep a node's old id when the regenerated section keeps its label.

    Ids are internal, but keeping them stable makes a regenerated section easier
    to compare and keeps references inside the section predictable. A label that
    no longer exists gets the new id the model supplied.
    """
    old_nodes = [node for node in (old_section or {}).get("nodes") or [] if isinstance(node, dict)]
    new_nodes = [node for node in replacement.get("nodes") or [] if isinstance(node, dict)]
    old_ids = {node.get("id") for node in old_nodes if node.get("id")}
    old_by_label: Dict[str, str] = {}
    for node in old_nodes:
        label = str(node.get("label") or "").strip().lower()
        if label and node.get("id"):
            old_by_label.setdefault(label, node["id"])
    new_ids = {node.get("id") for node in new_nodes}
    mapping: Dict[str, str] = {}
    claimed: set = set()
    for node in new_nodes:
        label = str(node.get("label") or "").strip().lower()
        preferred = old_by_label.get(label)
        current = node.get("id")
        if (
            preferred
            and preferred in old_ids
            and preferred not in new_ids
            and preferred not in claimed
            and current
        ):
            mapping[current] = preferred
            claimed.add(preferred)
    if not mapping:
        return
    for node in new_nodes:
        node["id"] = mapping.get(node.get("id"), node.get("id"))
    for position, edge in enumerate(replacement.get("edges") or []):
        if not isinstance(edge, dict):
            continue
        edge["from"] = mapping.get(edge.get("from"), edge.get("from"))
        edge["to"] = mapping.get(edge.get("to"), edge.get("to"))
        edge["id"] = f"{edge['from']}->{edge['to']}:{position}"


def replace_section(
    map_data: Dict[str, Any],
    section_key: str,
    payload: Any,
    *,
    source_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Return a copy of the map with exactly one section replaced.

    The other sections are copied unchanged, so regenerating one part can never
    rewrite the rest of the map. Evidence in the new section is verified against
    ``source_text`` and node ids are kept when the label stays the same.
    """
    if not isinstance(map_data, dict) or not isinstance(map_data.get("sections"), list):
        raise ValueError("The stored concept map has no sections.")
    sections = map_data["sections"]
    index = next(
        (position for position, section in enumerate(sections) if section.get("key") == section_key),
        None,
    )
    if index is None:
        raise KeyError(section_key)

    used_keys = {section.get("key") for section in sections if section.get("key") != section_key}
    replacement = normalize_section(
        payload,
        fallback_title=sections[index].get("title") or "Section",
        used_keys=used_keys,
        source_text=source_text,
    )
    replacement["key"] = section_key
    _preserve_node_ids(sections[index], replacement)
    for node in replacement["nodes"]:
        node["section"] = section_key
    updated = dict(map_data)
    updated["sections"] = [
        dict(section) if position != index else replacement
        for position, section in enumerate(sections)
    ]
    return updated


def map_stats(map_data: Dict[str, Any]) -> Dict[str, int]:
    sections = map_data.get("sections") or [] if isinstance(map_data, dict) else []
    nodes = sum(len(section.get("nodes") or []) for section in sections)
    edges = sum(len(section.get("edges") or []) for section in sections)
    document_nodes = sum(
        1
        for section in sections
        for node in section.get("nodes") or []
        if node.get("source") == "document"
    )
    return {
        "sections": len(sections),
        "nodes": nodes,
        "edges": edges,
        "document_nodes": document_nodes,
        "ai_nodes": nodes - document_nodes,
    }
