
"""
Question bank:
- Import real PYQs with source-paper references.
- Classify questions by topic.
- Flag duplicate questions.
- Generate clearly labelled AI questions using Gemini.
- Ground generated questions in uploaded notes.
"""

import logging
import re

from chatbot.llm import get_provider
from .library import MARK_RE, question_blocks, search
from .models import Document, Question, Topic
from .reasoning import toks
from .services import parse_json

logger = logging.getLogger(__name__)

NUM = re.compile(
    r"^\s*(?:q\.?\s*\d+[.):]?|\d+\s*[.)])\s*",
    re.I
)

KINDS = {
    "short": "short-answer",
    "long": "long-answer",
    "mcq": "multiple-choice",
    "application": "application-based",
    "conceptual": "conceptual"
}

DUP = 0.80
MAX_QUESTIONS = 20


def classify_topic(user, text, subject_id=None):
    """Identify the topic whose words are best covered by a question."""

    words = toks(text)
    best = None
    best_score = 0.0

    qs = Topic.objects.filter(unit__subject__user=user)

    if subject_id:
        qs = qs.filter(unit__subject_id=subject_id)

    for topic in qs.select_related("unit"):
        topic_words = toks(topic.title)

        if not topic_words:
            continue

        score = len(topic_words & words) / len(topic_words)

        if score > best_score:
            best = topic
            best_score = score

    return best if best_score >= 0.5 else None


def _dup_of(question_tokens, pool):
    """Find an existing highly similar question."""

    for question_id, existing_tokens in pool:

        if len(question_tokens) < 3 or len(existing_tokens) < 3:
            continue

        union = question_tokens | existing_tokens

        if not union:
            continue

        similarity = len(
            question_tokens & existing_tokens
        ) / len(union)

        if similarity >= DUP:
            return question_id

    return None


def import_pyqs(user):
    """
    Import real previous-year questions.
    Preserve their source document and flag duplicates.
    """

    made = 0

    known = set(
        Question.objects.filter(
            user=user,
            source="pyq"
        ).values_list("document_id", "text")
    )

    pool = [
        (i, toks(text))
        for i, text in Question.objects.filter(
            user=user,
            duplicate_of__isnull=True
        ).values_list("id", "text")
    ]

    documents = Document.objects.filter(
        user=user,
        kind="pyq"
    ).order_by("created_at")

    for document in documents:

        for block in question_blocks(document):

            text = NUM.sub("", block, count=1).strip()[:1500]

            if len(text) < 15:
                continue

            if (document.id, text) in known:
                continue

            found = sum(
                int(mark)
                for mark in MARK_RE.findall(block)
            )

            marks_valid = 1 <= found <= 25

            question_tokens = toks(text)

            topic = classify_topic(
                user,
                text,
                document.subject_id
            )

            duplicate_id = _dup_of(
                question_tokens,
                pool
            )

            question = Question.objects.create(
                user=user,
                subject_id=(
                    document.subject_id
                    or (
                        topic.unit.subject_id
                        if topic else None
                    )
                ),
                topic=topic,
                document=document,
                text=text,
                marks=found if marks_valid else 5,
                marks_known=marks_valid,
                qtype=(
                    "long"
                    if marks_valid and found >= 8
                    else "short"
                ),
                source="pyq",
                year=document.year,
                duplicate_of_id=duplicate_id
            )

            if not duplicate_id:
                pool.append((question.id, question_tokens))

            known.add((document.id, text))
            made += 1

    return made


def _clean(data, kind, marks):
    """
    Validate Gemini output before saving a question.
    """

    question_text = str(data.get("q", "")).strip()

    if not 10 <= len(question_text) <= 900:
        return None

    options = []

    if kind == "mcq":

        raw_options = data.get("options", [])

        if not isinstance(raw_options, list):
            return None

        options = [
            str(option).strip()[:200]
            for option in raw_options
        ]

        if len(options) != 4:
            return None

        if len(set(options)) != 4:
            return None

        try:
            answer_index = int(data.get("answer_index"))
        except (TypeError, ValueError):
            return None

        if answer_index not in (0, 1, 2, 3):
            return None

        reference_answer = options[answer_index]

    else:

        reference_answer = str(
            data.get("answer", "")
        ).strip()[:1500]

        # Reject questions without a meaningful answer.
        if len(reference_answer) < 15:
            return None

    try:
        difficulty = int(data.get("difficulty", 2))
        difficulty = min(3, max(1, difficulty))
    except (TypeError, ValueError):
        difficulty = 2

    return {
        "text": question_text,
        "options": options,
        "reference_answer": reference_answer,
        "difficulty": difficulty
    }


def _build_context(matches):
    """Build labelled context from retrieved note chunks."""

    sections = []

    for index, match in enumerate(matches, start=1):

        score, title, chunk = match

        sections.append(
            f"""
SOURCE {index}
DOCUMENT: {title}
RELEVANCE SCORE: {score:.3f}

CONTENT:
{chunk}
"""
        )

    return "\n\n".join(sections)


def _build_prompt(
    subject,
    topic_name,
    kind,
    marks,
    count,
    instructions,
    context_label,
    context
):
    """Build the structured Gemini generation prompt."""

    if kind == "mcq":

        output_format = """
{
  "q": "Question text",
  "options": [
    "Option A",
    "Option B",
    "Option C",
    "Option D"
  ],
  "answer_index": 0,
  "difficulty": 1,
  "answer": "Explanation of the correct answer"
}
"""

    else:

        output_format = """
{
  "q": "Question text",
  "answer": "Detailed model answer",
  "difficulty": 2
}
"""

    return f"""
You are an experienced university examination question setter.

Your task is to generate high-quality examination questions
using the supplied academic material.

SUBJECT: {subject.name}
TOPIC: {topic_name}
QUESTION TYPE: {KINDS[kind]}
MARKS PER QUESTION: {marks}
REQUESTED NUMBER OF QUESTIONS: {count}

{instructions}

QUESTION GENERATION RULES:

1. Generate questions directly related to the selected topic.
2. Use the supplied material as the primary source.
3. Do not invent definitions, facts, formulas or examples.
4. Avoid repeating the same concept in different words.
5. Cover different concepts present in the supplied material.
6. Include conceptual understanding and application questions
   when supported by the material.
7. Match the answer length to the allocated marks.
8. Use clear university-level examination language.
9. Difficulty must be:
   1 = Easy
   2 = Medium
   3 = Hard
10. Generate up to the requested number of questions.
11. If there is insufficient source material, return fewer questions.
12. Never label AI-generated questions as real PYQs.

For multiple-choice questions:
- Provide exactly four distinct options.
- Only one option must be correct.
- Make incorrect options plausible.
- Provide the correct answer index.

For descriptive questions:
- Provide a meaningful model answer.
- Ensure the answer is supported by the supplied material.

OUTPUT REQUIREMENTS:

Return ONLY a valid JSON array.
Do not use Markdown code fences.
Do not include explanations outside the JSON array.

Each object must follow this structure:

{output_format}

{context_label}:

{context}
"""


def generate(user, subject, topic, kind, marks, count, basis):
    """
    Generate AI questions using Gemini and the selected source material.

    basis='notes':
        Generate questions using uploaded study notes.

    basis='pattern':
        Generate new questions inspired by imported PYQ patterns.
    """

    # Validate generation parameters.

    if kind not in KINDS:
        return [], "Invalid question type selected."

    if basis not in ("notes", "pattern"):
        return [], "Invalid question-generation basis."

    try:
        count = max(1, min(int(count), MAX_QUESTIONS))
        marks = max(1, min(int(marks), 25))
    except (TypeError, ValueError):
        return [], "Invalid question count or marks."

    if not subject:
        return [], "Please select a subject."

    if topic and topic.unit.subject_id != subject.id:
        return [], "The selected topic does not belong to this subject."

    # Initialize Gemini.

    provider = get_provider()

    if not provider:
        return [], (
            "Gemini is not configured. "
            "Check OPENAI_API_KEY in backend/.env."
        )

    topic_name = topic.title if topic else subject.name

    # -------------------------------------------------
    # MODE 1: GENERATE FROM STUDENT NOTES
    # -------------------------------------------------

    if basis == "notes":

        matches = search(
        user,
        topic_name,
        "notes",
        k=12,
        subject_id=subject.id,
        unit_id=topic.unit_id if topic else None
    )

        if not matches:
            return [], (
                f"No relevant notes found for '{topic_name}'. "
                "Upload notes for this subject or check the topic."
            )

        context = _build_context(matches)

        context_label = "STUDENT'S UPLOADED STUDY NOTES"

        instructions = """
STRICT SOURCE-GROUNDING RULES:

- Every question must be answerable using the supplied notes.
- Every model answer must be supported by the supplied notes.
- Do not use unrelated general knowledge to fill missing information.
- Do not generate questions based only on the topic title.
- Prefer important definitions, explanations, comparisons,
  processes, advantages, disadvantages and examples.
- Cover different concepts rather than repeatedly testing one paragraph.
- If the notes do not contain enough information, generate fewer questions.
"""

        source = "notes_ai"

    # -------------------------------------------------
    # MODE 2: GENERATE USING PYQ QUESTION PATTERNS
    # -------------------------------------------------

    else:

        examples = Question.objects.filter(
            user=user,
            source="pyq",
            subject=subject,
            duplicate_of__isnull=True
        ).select_related("topic")

        if topic:
            examples = examples.filter(topic=topic)

        examples = list(examples[:12])

        if not examples:
            return [], (
                "No previous-year questions found for this selection. "
                "Upload question papers and import PYQs first."
            )

        context = "\n\n".join(
            f"""
QUESTION: {question.text}
MARKS: {question.marks}
QUESTION TYPE: {question.qtype}
"""
            for question in examples
        )

        context_label = "UPLOADED PREVIOUS-YEAR QUESTION PATTERNS"

        instructions = """
Use the previous-year questions ONLY to understand examination style.

- Generate new practice questions.
- Do not copy existing questions.
- Do not claim generated questions are actual PYQs.
- Use the selected subject and topic.
- Avoid near-identical questions.
- Do not assume the PYQ examples contain all factual answers.
"""

        source = "pattern_ai"

    # -------------------------------------------------
    # GENERATE USING GEMINI
    # -------------------------------------------------

    prompt = _build_prompt(
        subject=subject,
        topic_name=topic_name,
        kind=kind,
        marks=marks,
        count=count,
        instructions=instructions,
        context_label=context_label,
        context=context
    )

    try:

        raw = provider.complete(
            prompt,
            [{
                "role": "user",
                "content": (
                    f"Generate up to {count} distinct "
                    f"{KINDS[kind]} questions for {topic_name}. "
                    "Follow the output schema exactly."
                )
            }]
        )

        parsed = parse_json(raw)

        if not isinstance(parsed, list):
            return [], (
                "Gemini returned an invalid response. "
                "Please try again."
            )

        items = []

        for data in parsed:

            if not isinstance(data, dict):
                continue

            cleaned = _clean(data, kind, marks)

            if cleaned:
                items.append(cleaned)

    except Exception:
        logger.exception("Gemini question generation failed.")

        return [], (
            "Question generation failed. "
            "Check the backend terminal for the detailed error."
        )

    if not items:
        return [], (
            "Gemini did not return valid questions with model answers. "
            "Try a different topic or upload more detailed notes."
        )

    # -------------------------------------------------
    # DUPLICATE DETECTION
    # -------------------------------------------------

    pool = [
        (question_id, toks(text))
        for question_id, text in Question.objects.filter(
            user=user
        ).values_list("id", "text")
    ]

    output = []

    for item in items:

        if len(output) >= count:
            break

        question_tokens = toks(item["text"])

        duplicate_id = _dup_of(
            question_tokens,
            pool
        )

        if duplicate_id:
            continue

        # Save only validated questions.

        question = Question.objects.create(
            user=user,
            subject=subject,
            topic=topic,
            text=item["text"],
            marks=marks,
            marks_known=True,
            qtype=kind,
            source=source,
            difficulty=item["difficulty"],
            reference_answer=item["reference_answer"],
            options=item["options"]
        )

        output.append(question)

        pool.append((
            question.id,
            question_tokens
        ))

    if not output:
        return [], (
            "All generated questions were rejected as duplicates. "
            "Try another topic or upload additional notes."
        )

    return output, ""
