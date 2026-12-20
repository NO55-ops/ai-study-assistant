"""Original practice question bank shared by the Library and Tests features.

Every question here is an original AI-style practice question written for this
application. None is copied from an official examination board paper, and none
should be described as a past-paper question.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

SOURCE_LABEL = "original_ai_practice"
DIFFICULTIES = ("easy", "medium", "hard")
QUESTION_TYPES = ("multiple_choice", "true_false", "short_answer", "fill_in_blank")

QUESTIONS: List[Dict[str, Any]] = [
    # Mathematics
    {
        "id": "math-quad-1", "subject": "Mathematics", "topic": "Quadratic Equations",
        "subtopic": "Factorisation", "difficulty": "easy", "type": "multiple_choice",
        "question": "Which expression is a factorisation of x^2 - 5x + 6?",
        "options": ["(x - 2)(x - 3)", "(x + 2)(x + 3)", "(x - 1)(x - 6)", "(x - 2)(x + 3)"],
        "correct_answer": "A",
        "explanation": "The numbers -2 and -3 add to -5 and multiply to 6, so the expression is (x - 2)(x - 3).",
    },
    {
        "id": "math-quad-2", "subject": "Mathematics", "topic": "Quadratic Equations",
        "subtopic": "Discriminant", "difficulty": "medium", "type": "short_answer",
        "question": "What is the discriminant of 2x^2 + 3x - 2 = 0?",
        "answer": "25",
        "explanation": "The discriminant is b^2 - 4ac = 9 - 4(2)(-2) = 25.",
    },
    {
        "id": "math-quad-3", "subject": "Mathematics", "topic": "Quadratic Equations",
        "subtopic": "Number of roots", "difficulty": "medium", "type": "true_false",
        "question": "If the discriminant of a quadratic equation is negative, the equation has two distinct real roots.",
        "correct_answer": "false",
        "explanation": "A negative discriminant means there are no real roots.",
    },
    {
        "id": "math-alg-1", "subject": "Mathematics", "topic": "Algebra",
        "subtopic": "Rearranging formulae", "difficulty": "easy", "type": "fill_in_blank",
        "question": "If y = 3x + 2, then x = (y - 2) / ____.",
        "answer": "3",
        "explanation": "Subtract 2 from both sides, then divide by 3.",
    },
    {
        "id": "math-geo-1", "subject": "Mathematics", "topic": "Geometry",
        "subtopic": "Angles in a triangle", "difficulty": "easy", "type": "multiple_choice",
        "question": "Two angles of a triangle measure 45 degrees and 65 degrees. What is the third angle?",
        "options": ["60 degrees", "70 degrees", "80 degrees", "110 degrees"],
        "correct_answer": "B",
        "explanation": "Angles in a triangle total 180 degrees, so the third angle is 180 - 45 - 65 = 70 degrees.",
    },
    {
        "id": "math-geo-2", "subject": "Mathematics", "topic": "Geometry",
        "subtopic": "Circle theorems", "difficulty": "medium", "type": "short_answer",
        "question": "An angle at the centre of a circle is twice the angle at the circumference standing on the same arc. If the angle at the circumference is 38 degrees, what is the angle at the centre?",
        "answer": "76",
        "explanation": "The angle at the centre is 2 x 38 = 76 degrees.",
    },
    # Physics
    {
        "id": "phys-mech-1", "subject": "Physics", "topic": "Forces and Motion",
        "subtopic": "Newton's second law", "difficulty": "easy", "type": "multiple_choice",
        "question": "A 2 kg object accelerates at 3 m/s^2. What is the resultant force on it?",
        "options": ["1.5 N", "5 N", "6 N", "9 N"],
        "correct_answer": "C",
        "explanation": "Force = mass x acceleration = 2 x 3 = 6 N.",
    },
    {
        "id": "phys-mech-2", "subject": "Physics", "topic": "Forces and Motion",
        "subtopic": "Velocity and acceleration", "difficulty": "medium", "type": "fill_in_blank",
        "question": "A car increases its velocity from 10 m/s to 30 m/s in 4 s. Its acceleration is ____ m/s^2.",
        "answer": "5",
        "explanation": "Acceleration = change in velocity / time = (30 - 10) / 4 = 5 m/s^2.",
    },
    {
        "id": "phys-elec-1", "subject": "Physics", "topic": "Electricity",
        "subtopic": "Ohm's law", "difficulty": "easy", "type": "short_answer",
        "question": "A resistor of 4 ohms has a current of 2 A through it. What is the voltage across it?",
        "answer": "8",
        "explanation": "Voltage = current x resistance = 2 x 4 = 8 V.",
    },
    {
        "id": "phys-elec-2", "subject": "Physics", "topic": "Electricity",
        "subtopic": "Series circuits", "difficulty": "medium", "type": "true_false",
        "question": "In a series circuit, the current is the same through every component.",
        "correct_answer": "true",
        "explanation": "A series circuit has one path, so the same current flows through each component.",
    },
    # Chemistry
    {
        "id": "chem-atom-1", "subject": "Chemistry", "topic": "Atomic Structure",
        "subtopic": "Subatomic particles", "difficulty": "easy", "type": "multiple_choice",
        "question": "Which particle has a positive charge?",
        "options": ["Proton", "Neutron", "Electron", "Photon"],
        "correct_answer": "A",
        "explanation": "Protons are positive, electrons are negative and neutrons have no charge.",
    },
    {
        "id": "chem-atom-2", "subject": "Chemistry", "topic": "Atomic Structure",
        "subtopic": "Isotopes", "difficulty": "medium", "type": "short_answer",
        "question": "Atoms of the same element with different numbers of neutrons are called ____.",
        "answer": "isotopes",
        "explanation": "Isotopes have the same number of protons but different numbers of neutrons.",
    },
    {
        "id": "chem-bond-1", "subject": "Chemistry", "topic": "Bonding",
        "subtopic": "Ionic bonding", "difficulty": "medium", "type": "true_false",
        "question": "Ionic bonds form when electrons are transferred from a metal atom to a non-metal atom.",
        "correct_answer": "true",
        "explanation": "Metals lose electrons to form positive ions; non-metals gain them to form negative ions.",
    },
    {
        "id": "chem-bond-2", "subject": "Chemistry", "topic": "Bonding",
        "subtopic": "Covalent bonding", "difficulty": "easy", "type": "fill_in_blank",
        "question": "A covalent bond shares one or more pairs of ____ between atoms.",
        "answer": "electrons",
        "explanation": "Covalent bonds are formed by shared pairs of electrons.",
    },
    # Biology
    {
        "id": "bio-cell-1", "subject": "Biology", "topic": "Cells",
        "subtopic": "Organelles", "difficulty": "easy", "type": "multiple_choice",
        "question": "Which organelle releases energy from glucose during respiration?",
        "options": ["Nucleus", "Ribosome", "Mitochondrion", "Cell wall"],
        "correct_answer": "C",
        "explanation": "Mitochondria are the main site of aerobic respiration.",
    },
    {
        "id": "bio-cell-2", "subject": "Biology", "topic": "Cells",
        "subtopic": "Photosynthesis", "difficulty": "medium", "type": "short_answer",
        "question": "Which green pigment absorbs light energy for photosynthesis?",
        "answer": "chlorophyll",
        "explanation": "Chlorophyll in chloroplasts absorbs light energy.",
    },
    {
        "id": "bio-gen-1", "subject": "Biology", "topic": "Genetics",
        "subtopic": "Inheritance", "difficulty": "medium", "type": "fill_in_blank",
        "question": "A section of DNA that codes for a protein is called a ____.",
        "answer": "gene",
        "explanation": "A gene is a section of DNA that carries the code for a protein.",
    },
    {
        "id": "bio-gen-2", "subject": "Biology", "topic": "Genetics",
        "subtopic": "Alleles", "difficulty": "hard", "type": "true_false",
        "question": "An organism with two identical alleles for a gene is heterozygous for that gene.",
        "correct_answer": "false",
        "explanation": "Two identical alleles make the organism homozygous; heterozygous means the alleles differ.",
    },
    # English
    {
        "id": "eng-gram-1", "subject": "English", "topic": "Grammar",
        "subtopic": "Sentence structure", "difficulty": "easy", "type": "multiple_choice",
        "question": "Which sentence contains a subordinate clause?",
        "options": [
            "The rain stopped.",
            "We left early because the road was flooded.",
            "Students read and wrote.",
            "The bell rang loudly.",
        ],
        "correct_answer": "B",
        "explanation": "\"because the road was flooded\" is a subordinate clause joined to the main clause.",
    },
    {
        "id": "eng-verb-1", "subject": "English", "topic": "Grammar",
        "subtopic": "Subject-verb agreement", "difficulty": "medium", "type": "fill_in_blank",
        "question": "The list of items ____ on the desk. (is / are)",
        "answer": "is",
        "explanation": "The subject is \"the list\" (singular), so the verb is \"is\".",
    },
    {
        "id": "eng-vocab-1", "subject": "English", "topic": "Vocabulary",
        "subtopic": "Word meaning", "difficulty": "easy", "type": "short_answer",
        "question": "Give a word that means a short summary of the main points.",
        "answer": "summary|outline|overview",
        "explanation": "A summary or outline briefly states the main points.",
    },
    # History
    {
        "id": "hist-cold-1", "subject": "History", "topic": "The Cold War",
        "subtopic": "Origins", "difficulty": "easy", "type": "multiple_choice",
        "question": "Which plan provided economic aid to help rebuild Western Europe after the Second World War?",
        "options": ["The Berlin Airlift", "The Marshall Plan", "The Warsaw Pact", "The Truman Doctrine"],
        "correct_answer": "B",
        "explanation": "The Marshall Plan sent economic aid to Western Europe from 1948.",
    },
    {
        "id": "hist-cold-2", "subject": "History", "topic": "The Cold War",
        "subtopic": "Cuban Missile Crisis", "difficulty": "medium", "type": "short_answer",
        "question": "In which year did the Cuban Missile Crisis take place?",
        "answer": "1962",
        "explanation": "The Cuban Missile Crisis happened in October 1962.",
    },
    {
        "id": "hist-cold-3", "subject": "History", "topic": "The Cold War",
        "subtopic": "Alliances", "difficulty": "medium", "type": "true_false",
        "question": "The Warsaw Pact was a military alliance led by the Soviet Union.",
        "correct_answer": "true",
        "explanation": "The Warsaw Pact was formed in 1955 as a Soviet-led military alliance.",
    },
    # Computer Science
    {
        "id": "cs-algo-1", "subject": "Computer Science", "topic": "Algorithms",
        "subtopic": "Searching", "difficulty": "easy", "type": "multiple_choice",
        "question": "Which search can work on an unsorted list by checking items one at a time?",
        "options": ["Linear search", "Binary search", "Quick sort", "Depth-first search"],
        "correct_answer": "A",
        "explanation": "Linear search checks each item in order and does not need sorted data.",
    },
    {
        "id": "cs-algo-2", "subject": "Computer Science", "topic": "Algorithms",
        "subtopic": "Binary search", "difficulty": "medium", "type": "true_false",
        "question": "Binary search requires the data to be sorted first.",
        "correct_answer": "true",
        "explanation": "Binary search repeatedly halves a sorted range, so the data must be ordered.",
    },
    {
        "id": "cs-prog-1", "subject": "Computer Science", "topic": "Programming",
        "subtopic": "Variables", "difficulty": "easy", "type": "fill_in_blank",
        "question": "A named storage location whose value can change while a program runs is called a ____.",
        "answer": "variable",
        "explanation": "A variable stores a value that can be reassigned during execution.",
    },
]

_BY_ID = {item["id"]: item for item in QUESTIONS}


def public_question(question: Dict[str, Any], include_answer: bool = True) -> Dict[str, Any]:
    item = dict(question)
    item["source"] = SOURCE_LABEL
    if not include_answer:
        item.pop("correct_answer", None)
        item.pop("answer", None)
        item.pop("explanation", None)
    return item


def list_subjects() -> List[Dict[str, Any]]:
    subjects: Dict[str, Dict[str, Any]] = {}
    for item in QUESTIONS:
        subject = subjects.setdefault(item["subject"], {
            "subject": item["subject"],
            "question_count": 0,
            "topics": {},
        })
        subject["question_count"] += 1
        topic = subject["topics"].setdefault(item["topic"], {
            "topic": item["topic"],
            "question_count": 0,
            "subtopics": set(),
            "difficulty": {},
        })
        topic["question_count"] += 1
        topic["subtopics"].add(item["subtopic"])
        topic["difficulty"][item["difficulty"]] = topic["difficulty"].get(item["difficulty"], 0) + 1
    result = []
    for subject in sorted(subjects.values(), key=lambda row: row["subject"]):
        topics = []
        for topic in sorted(subject["topics"].values(), key=lambda row: row["topic"]):
            topics.append({
                "topic": topic["topic"],
                "question_count": topic["question_count"],
                "subtopics": sorted(topic["subtopics"]),
                "difficulty": topic["difficulty"],
            })
        result.append({
            "subject": subject["subject"],
            "question_count": subject["question_count"],
            "topics": topics,
        })
    return result


def search_questions(
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    q: Optional[str] = None,
    question_type: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    subject_key = str(subject or "").strip().lower()
    topic_key = str(topic or "").strip().lower()
    difficulty_key = str(difficulty or "").strip().lower()
    type_key = str(question_type or "").strip().lower()
    query = str(q or "").strip().lower()
    matches = []
    for item in QUESTIONS:
        if subject_key and item["subject"].lower() != subject_key:
            continue
        if topic_key and item["topic"].lower() != topic_key:
            continue
        if difficulty_key and item["difficulty"].lower() != difficulty_key:
            continue
        if type_key and item["type"].lower() != type_key:
            continue
        if query:
            haystack = " ".join([
                item["subject"], item["topic"], item["subtopic"],
                item["question"], item.get("explanation", ""),
            ]).lower()
            if query not in haystack:
                continue
        matches.append(public_question(item))
    return matches[: max(1, min(int(limit or 50), 200))]


def practice_set(
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    count: int = 8,
) -> List[Dict[str, Any]]:
    pool = search_questions(
        subject=subject, topic=topic, difficulty=difficulty,
        question_type=question_type, limit=200,
    )
    size = max(1, min(int(count or 8), 50, len(pool) or 1))
    if not pool:
        return []
    # Deterministic rotation keeps the same practice selection for the same filters.
    seed = sum(ord(char) for char in f"{subject or ''}|{topic or ''}|{difficulty or ''}")
    offset = seed % len(pool)
    rotated = pool[offset:] + pool[:offset]
    return [public_question(item, include_answer=False) for item in rotated[:size]]


def _normalize(value: Any) -> str:
    text = str(value or "").strip().lower().replace("\u2019", "'")
    text = re.sub(r"[^a-z0-9\s'.^/+=-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _answer_correct(question: Dict[str, Any], given: Any) -> bool:
    normalized = _normalize(given)
    if not normalized:
        return False
    q_type = question["type"]
    if q_type == "multiple_choice":
        label = str(question.get("correct_answer") or "").strip().upper()
        options = question.get("options") or []
        accepted = {_normalize(label)}
        if label in {"A", "B", "C", "D"}:
            index = ord(label) - ord("A")
            if index < len(options):
                accepted.add(_normalize(options[index]))
        return normalized in accepted
    if q_type == "true_false":
        accepted = {"true", "t", "yes"} if str(question.get("correct_answer")).lower() == "true" else {"false", "f", "no"}
        return normalized in accepted
    parts = [part for part in re.split(r"[|;]", str(question.get("answer") or question.get("correct_answer") or "")) if part.strip()]
    for part in parts:
        candidate = _normalize(part)
        if candidate and (normalized == candidate or (len(candidate) >= 3 and candidate in normalized)):
            return True
    return False


def grade_practice(answers: Dict[str, Any]) -> Dict[str, Any]:
    """Grade a practice attempt keyed by question id. Answers stay server-side."""
    rows = []
    correct = 0
    for index, (question_id, given) in enumerate((answers or {}).items()):
        question = _BY_ID.get(str(question_id))
        if not question:
            continue
        is_correct = _answer_correct(question, given)
        if is_correct:
            correct += 1
        answer_key = question.get("correct_answer")
        if question["type"] == "multiple_choice":
            options = question.get("options") or []
            label = str(answer_key or "").upper()
            text_key = options[ord(label) - ord("A")] if label in {"A", "B", "C", "D"} and ord(label) - ord("A") < len(options) else label
        elif question["type"] == "true_false":
            text_key = "True" if str(answer_key).lower() == "true" else "False"
        else:
            text_key = str(question.get("answer") or answer_key or "")
        rows.append({
            "index": index,
            "question_id": question_id,
            "question": question["question"],
            "subject": question["subject"],
            "topic": question["topic"],
            "difficulty": question["difficulty"],
            "type": question["type"],
            "given_answer": str(given or ""),
            "correct_answer": text_key,
            "is_correct": is_correct,
            "explanation": question.get("explanation", ""),
        })
    total = len(rows)
    return {
        "total_questions": total,
        "correct": correct,
        "incorrect": total - correct,
        "accuracy_percent": round((correct / total) * 100) if total else 0,
        "questions": rows,
    }
