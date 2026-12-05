"""Grounded answer generation.

Produces conservative, source-grounded answers from the eligibility result,
the structured Opportunity record and retrieved evidence chunks. Runs fully
deterministically when no LLM key is configured (returning templates that only
ever state retrieved facts). With an LLM key, generation is delegated to the
LLM with the retrieved context and the strict RAG system prompt, but every
answer must still carry deterministic source citations.

Rules enforced here:
  - deadlines/benefits/documents/URLs are never invented
  - the Eligibility Engine output is never altered
  - if nothing was retrieved, a conservative "not verified" answer is used
"""

from datetime import date
from typing import Optional

from app.rag.retriever import RetrievalResult
from app.services import llm


def _past_tense_day(value) -> str:
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    if isinstance(value, str):
        try:
            return date.fromisoformat(value).strftime("%d %b %Y")
        except ValueError:
            return value
    return str(value)


def _format_source(title: str, source_name: Optional[str], source_url: Optional[str], page: Optional[int] = None) -> dict:
    return {
        "title": title or "Official document",
        "source_name": source_name,
        "page": page,
        "url": source_url,
    }


def _opportunity_source(opportunity) -> dict:
    entity = opportunity.name or opportunity.type.replace("_", " ") or "Official record"
    return _format_source(
        f"{entity} — Official record",
        opportunity.official_source or opportunity.provider,
        opportunity.source_url or opportunity.application_url,
    )


def _chunk_sources(chunks: list[RetrievalResult]) -> list[dict]:
    seen = set()
    sources = []
    for chunk in chunks:
        key = (chunk.document_id, chunk.page_number)
        if key in seen:
            continue
        seen.add(key)
        sources.append(_format_source(chunk.title, chunk.source_name, chunk.source_url, chunk.page_number))
    return sources


def _section_chunk(chunks: list[RetrievalResult], *sections: str) -> Optional[RetrievalResult]:
    wanted = {section.lower() for section in sections}
    for chunk in chunks:
        if chunk.section and chunk.section.lower() in wanted:
            return chunk
    return None


def _bullet_lines(text: str, limit: int = 8) -> str:
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        candidate = stripped.lstrip("•-*0123456789.) ")
        if not candidate:
            continue
        if len(stripped) > 240:
            candidate = candidate[:237].rstrip() + "..."
        lines.append(candidate)
        if len(lines) >= limit:
            break
    return "\n".join(f"• {line}" for line in lines)


def _first_paragraph(text: str, limit: int = 420) -> str:
    paragraph = " ".join(text.split())
    if len(paragraph) <= limit:
        return paragraph
    return paragraph[:limit].rstrip() + "..."


def _stale_warning(chunks: list[RetrievalResult]) -> str:
    if any(chunk.is_stale for chunk in chunks):
        return (
            "\n\nThis information may have changed. Please verify the latest "
            "details from the official source."
        )
    return ""


_NOT_VERIFIED = (
    "I couldn't find enough verified information in the available sources to "
    "answer that accurately."
)

_TERMINAL_NOTE = (
    "\n\nThis is based on the criteria currently available in our database. "
    "Please verify the latest details on the official source before applying."
)


class _MissingOpportunity:
    """Falsy stand-in when no opportunity was resolved, so template builders
    can run without structured fields. Nothing here is ever presented as fact:
    every field is falsy and ``bool`` is False."""

    name = None
    type = "opportunity"
    provider = None
    description = ""
    benefit = None
    documents = None
    application_url = None
    official_source = None
    source_url = None
    deadline = None

    def __bool__(self) -> bool:
        return False


def _document_answer(opportunity, chunks) -> tuple[str, list[dict], float]:
    sources = _chunk_sources(chunks[:2])
    if not sources:
        sources = [_opportunity_source(opportunity)]

    if opportunity.documents:
        documents = opportunity.documents or []
        if isinstance(documents, str):
            documents = [documents]
        message = "Based on the verified source, you will typically need:\n" + "\n".join(
            f"• {doc}" for doc in documents[:10]
        )
        message += _TERMINAL_NOTE
        return message, sources, 0.75

    section = _section_chunk(chunks, "Documents Required")
    if section:
        bullet_lines = _bullet_lines(section.content)
        message = (
            f"According to the source ({section.source_name or 'the official document'}), "
            f"the required documents are:\n{bullet_lines}"
        ) + _stale_warning(chunks)
        return message, sources, 0.8

    message = (
        "I couldn't find the required documents list in the currently "
        "available verified sources." + _TERMINAL_NOTE
    )
    return message, sources, 0.2


def _deadline_answer(opportunity, chunks) -> tuple[str, list[dict], float]:
    sources = _chunk_sources(chunks[:2]) or [_opportunity_source(opportunity)]

    if opportunity.deadline:
        message = (
            f"The application deadline is {_past_tense_day(opportunity.deadline)}, "
            f"according to the official records."
        )
        message += _TERMINAL_NOTE
        return message, sources, 0.9

    section = _section_chunk(chunks, "Deadline", "Last Date to Apply")
    if section:
        excerpt = _first_paragraph(section.content, 260)
        message = (
            f"According to the source: {excerpt}"
        ) + _stale_warning(chunks)
        return message, sources, 0.7

    message = (
        "I couldn't verify a current deadline from the available official "
        "sources." + _TERMINAL_NOTE
    )
    return message, sources, 0.15


def _benefit_answer(opportunity, chunks) -> tuple[str, list[dict], float]:
    sources = _chunk_sources(chunks[:2]) or [_opportunity_source(opportunity)]

    if opportunity.benefit:
        message = f"The benefit is: {opportunity.benefit}." + _TERMINAL_NOTE
        return message, sources, 0.85

    section = _section_chunk(chunks, "Benefits", "Scholarship Amount")
    if section:
        excerpt = _first_paragraph(section.content, 340)
        message = (
            f"According to the source: {excerpt}"
        ) + _stale_warning(chunks)
        return message, sources, 0.75

    message = (
        "I couldn't find the financial benefit in the currently available "
        "verified sources." + _TERMINAL_NOTE
    )
    return message, sources, 0.15


def _application_answer(opportunity, chunks) -> tuple[str, list[dict], float]:
    sources = _chunk_sources(chunks[:2]) or [_opportunity_source(opportunity)]

    section = _section_chunk(chunks, "Application Process", "How to Apply")
    steps = _bullet_lines(section.content, 6) if section else ""
    lines = ["Based on the verified source:"]
    if steps:
        lines.append(steps)
    elif opportunity.description:
        lines.append(_first_paragraph(opportunity.description, 200))
    if opportunity.application_url:
        lines.append(f"\nYou can apply here: {opportunity.application_url}")
    message = "\n".join(lines)

    if not steps and not opportunity.application_url:
        message = (
            "I couldn't find application instructions or an official "
            "application link in the available sources." + _TERMINAL_NOTE
        )
        return message, sources, 0.15

    message += _stale_warning(chunks)
    return message, sources, 0.7 if steps or opportunity.application_url else 0.3


def _provider_answer(opportunity, chunks) -> tuple[str, list[dict], float]:
    sources = _chunk_sources(chunks[:1]) or [_opportunity_source(opportunity)]
    provider = opportunity.provider or "an official body"
    message = f"This {opportunity.type.replace('_', ' ')} is provided by {provider}."
    if opportunity.official_source:
        message += f" The official source is: {opportunity.official_source}."
    message += _TERMINAL_NOTE
    return message, sources, 0.8


def _eligibility_answer(
    opportunity, chunks, evaluation, is_self
) -> tuple[str, list[dict], float]:
    sources = _chunk_sources(chunks[:2]) or [_opportunity_source(opportunity)]

    criteria_section = _section_chunk(chunks, "Eligibility", "Eligibility Criteria")
    criteria_text = _first_paragraph(criteria_section.content, 300) if criteria_section else None

    if is_self and evaluation is not None:
        if evaluation.status == "eligible":
            message = (
                "Based on the current eligibility criteria, you **appear** "
                "eligible for this opportunity."
            )
        elif evaluation.status == "not_eligible":
            message = (
                "Based on the current eligibility criteria, you do not meet all "
                "the requirements for this opportunity."
            )
        else:
            message = (
                "Based on the current eligibility criteria, you appear partially "
                "eligible. Some information is still needed to confirm."
            )

        if evaluation.matched_criteria:
            message += "\n\nMatches: " + ", ".join(evaluation.matched_criteria) + "."
        if evaluation.missing_information:
            message += "\nInformation needed to confirm: " + ", ".join(evaluation.missing_information) + "."
        if evaluation.failed_criteria:
            message += "\n\nRequirements not met:\n" + "\n".join(
                f"• {detail}" for detail in evaluation.failed_criteria
            )
        if criteria_text and criteria_text.lower() not in message.lower():
            message += f"\n\nThe available criteria state: {criteria_text}"
        confidence = 0.7
    elif criteria_text:
        message = f"According to the verified source, eligibility is as follows:\n{criteria_text}"
        confidence = 0.75
    else:
        message = _NOT_VERIFIED
        confidence = 0.15

    message += _stale_warning(chunks)
    message += _TERMINAL_NOTE
    return message, sources, confidence


def _general_answer(opportunity, chunks) -> tuple[str, list[dict], float]:
    sources = _chunk_sources(chunks[:2]) or ([_opportunity_source(opportunity)] if opportunity else [])

    if opportunity and opportunity.description:
        message = _first_paragraph(opportunity.description, 420)
        if chunks:
            message += "\n\n" + _first_paragraph(chunks[0].content, 260)
        message += _TERMINAL_NOTE
        return message, sources, 0.7

    if chunks:
        message = _first_paragraph(chunks[0].content, 420) + _stale_warning(chunks)
        return message, sources, 0.65

    return _NOT_VERIFIED, [], 0.1


_FIELD_LABELS = ("Provider", "Eligibility", "Benefits", "Deadline", "Documents Required", "Application")


def _value_for(opportunity, chunks) -> dict:
    values = {}
    values["Provider"] = opportunity.provider if opportunity and opportunity.provider else "Not available in verified source."
    eligibility_section = _section_chunk(chunks, "Eligibility", "Eligibility Criteria")
    values["Eligibility"] = _first_paragraph(eligibility_section.content, 160) if eligibility_section else ("Not available in verified source.")
    benefit_section = _section_chunk(chunks, "Benefits", "Scholarship Amount")
    if benefit_section:
        values["Benefits"] = _first_paragraph(benefit_section.content, 160)
    elif opportunity and opportunity.benefit:
        values["Benefits"] = opportunity.benefit
    else:
        values["Benefits"] = "Not available in verified source."
    deadline = opportunity.deadline if opportunity else None
    values["Deadline"] = _past_tense_day(deadline) if deadline else "Not available in verified source."
    documents = (opportunity.documents if opportunity else None) or []
    if isinstance(documents, str):
        documents = [documents]
    values["Documents Required"] = ", ".join(documents[:5]) if documents else "Not available in verified source."
    values["Application"] = opportunity.application_url if opportunity and opportunity.application_url else "See official source."
    return values


def _comparison_answer(left, right, chunks_by_opportunity) -> tuple[str, list[dict], float]:
    def chunks_for(name: Optional[str]) -> list[RetrievalResult]:
        return list(chunks_by_opportunity.get(name or "", []))

    left_values = _value_for(left, chunks_for(left.name if left else None))
    right_values = _value_for(right, chunks_for(right.name if right else None))

    left_name = left.name if left else "Opportunity A"
    right_name = right.name if right else "Opportunity B"

    rows = ["**Feature** | **{left}** | **{right}**".format(left=left_name, right=right_name), "--- | --- | ---"]
    for label in _FIELD_LABELS:
        rows.append(f"**{label}** | {left_values[label]} | {right_values[label]}")

    message = (
        f"Here is a comparison between **{left_name}** and **{right_name}**:\n\n"
        + "\n".join(rows)
        + "\n\n'Not available in verified source' means the information could "
          "not be found in the trusted documents for that opportunity."
    )

    sources = _chunk_sources(chunks_for(left.name if left else None)[:2]) + _chunk_sources(chunks_for(right.name if right else None)[:2])
    if not sources:
        sources = ([_opportunity_source(left)] if left else []) + ([_opportunity_source(right)] if right else [])
    return message, sources, 0.7


def _finalize(message: str, sources: list[dict], confidence: float) -> dict:
    if confidence < 0.3:
        message = _NOT_VERIFIED
        confidence = 0.1
    confidence_label = (
        "high" if confidence >= 0.7 else "medium" if confidence >= 0.35 else "low"
    )
    return {
        "message": message,
        "sources": sources,
        "rag_confidence": confidence_label,
    }


def comparison_answer(left, right, chunks_by_opportunity) -> dict:
    """Public wrapper for the comparison template."""
    message, sources, confidence = _comparison_answer(left, right, chunks_by_opportunity)
    return _finalize(message, sources, confidence)


def generate_answer(
    classification,
    opportunity,
    chunks,
    evaluation=None,
) -> dict:
    """Return a grounded answer dict: ``message``, ``sources``, ``confidence``."""
    if opportunity is None:
        opportunity = _MissingOpportunity()
    kind = classification.kind
    if kind == "document_question":
        message, sources, confidence = _document_answer(opportunity, chunks)
    elif kind == "deadline_question":
        message, sources, confidence = _deadline_answer(opportunity, chunks)
    elif kind == "benefit_question":
        message, sources, confidence = _benefit_answer(opportunity, chunks)
    elif kind == "application_question":
        message, sources, confidence = _application_answer(opportunity, chunks)
    elif kind == "provider_question":
        message, sources, confidence = _provider_answer(opportunity, chunks)
    elif kind in ("eligibility_question", "ineligibility_question"):
        message, sources, confidence = _eligibility_answer(
            opportunity, chunks, evaluation, classification.is_self_eligibility
        )
    else:
        message, sources, confidence = _general_answer(opportunity, chunks)

    return _finalize(message, sources, confidence)



def answer_with_llm(
    user_message: str,
    deterministic: dict,
    opportunity,
    chunks,
    evaluation,
) -> Optional[dict]:
    """Refine reliable deterministic RAG answers through the LLM.

    Low-confidence answers always remain deterministic.
    Source citations and confidence are never changed by the LLM.
    """
    # Never let the LLM override weak or unverified retrieval.
    if deterministic.get("rag_confidence") != "high":
        return None

    if not llm.is_available():
        return None

    try:
        context = {
            "opportunity": opportunity.name if opportunity else None,
            "chunks": [chunk.content[:600] for chunk in chunks[:3]],
            "eligibility": evaluation.status if evaluation else None,
            "verified_answer": deterministic.get("message", ""),
        }

        generated = llm.generate_text(user_message, context=context)

        if not generated or len(generated.strip()) < 40:
            return None

        generated = generated.strip()

        # Reject malformed or incomplete-looking responses.
        if generated.startswith((":", ";", ",", ".", "*")):
            return None

        return {
            "message": generated,
            "sources": deterministic["sources"],
            "rag_confidence": deterministic["rag_confidence"],
        }

    except Exception:
        return None
