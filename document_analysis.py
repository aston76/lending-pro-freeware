"""Local, explainable document consistency analysis.

PDFs and images are processed on-device. The module extracts explicit facts,
keeps page-level evidence, and reports only factual mismatches or items that
need human verification. It never infers deception, emotion, or intent.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from ocr_identity import IdentityOcrError, recognize_document_page


ANALYZER_VERSION = "local-doc-consistency-1.0"
SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}
MAX_DOCUMENT_BYTES = 40 * 1024 * 1024
MAX_PAGES_PER_DOCUMENT = 80
MAX_TOTAL_PAGES = 120
MIN_TEXT_CHARACTERS = 45


class DocumentAnalysisError(ValueError):
    """Safe error that may be shown in the user interface."""


@dataclass(frozen=True)
class PageText:
    document_id: int
    document_name: str
    page: int
    text: str
    method: str
    confidence: float


def _plain(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value or ""))
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", normalized).strip()


def _key(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", _plain(value).upper())


def _clean_text(value: str) -> str:
    lines = []
    for raw_line in str(value or "").replace("\x00", " ").splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _safe_excerpt(line: str, limit: int = 180) -> str:
    clean = re.sub(r"\s+", " ", str(line or "")).strip()
    return clean if len(clean) <= limit else clean[: limit - 1].rstrip() + "…"


def _parse_date(value: str) -> str:
    text = _plain(value).upper()
    month_names = {
        "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
        "JUL": 7, "AUG": 8, "SEP": 9, "SEPT": 9, "OCT": 10, "NOV": 11, "DEC": 12,
    }
    for pattern in (
        r"\b(19\d{2}|20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b",
        r"\b(\d{1,2})[-/.](\d{1,2})[-/.](19\d{2}|20\d{2})\b",
    ):
        match = re.search(pattern, text)
        if not match:
            continue
        parts = [int(part) for part in match.groups()]
        if len(str(match.group(1))) == 4:
            year, month, day = parts
        else:
            first, second, year = parts
            if first <= 12 and second <= 12:
                return ""
            day, month = (first, second) if first > 12 else (second, first)
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return ""
    named = re.search(r"\b(\d{1,2})\s+([A-Z]{3,4})\s+(19\d{2}|20\d{2})\b", text)
    if named and named.group(2) in month_names:
        try:
            return date(int(named.group(3)), month_names[named.group(2)], int(named.group(1))).isoformat()
        except ValueError:
            return ""
    named = re.search(r"\b([A-Z]{3,4})\s+(\d{1,2}),?\s+(19\d{2}|20\d{2})\b", text)
    if named and named.group(1) in month_names:
        try:
            return date(int(named.group(3)), month_names[named.group(1)], int(named.group(2))).isoformat()
        except ValueError:
            return ""
    return ""


def _amount(value: str) -> float | None:
    cleaned = re.sub(r"[^0-9.,-]", "", value or "")
    if not cleaned:
        return None
    if cleaned.count(",") == 1 and "." not in cleaned:
        tail = cleaned.rsplit(",", 1)[1]
        cleaned = cleaned.replace(",", ".") if len(tail) == 2 else cleaned.replace(",", "")
    else:
        cleaned = cleaned.replace(",", "")
    try:
        result = float(cleaned)
    except ValueError:
        return None
    return result if 0 <= result <= 1_000_000_000 else None


def _source(page: PageText, line: str) -> dict:
    return {
        "document_id": page.document_id,
        "document_name": page.document_name,
        "page": page.page,
        "excerpt": _safe_excerpt(line),
    }


def _fact(kind: str, value, label: str, page: PageText, line: str) -> dict:
    return {
        "kind": kind,
        "value": value,
        "label": label,
        "source": _source(page, line),
    }


FACT_PATTERNS = {
    "full_name": (
        ("account holder", r"(?:account\s+holder|account\s+name)\s*[:#-]\s*(.+)$"),
        ("employee name", r"(?:employee|borrower|customer|applicant)\s+name\s*[:#-]\s*(.+)$"),
        ("full name", r"(?:full\s+name|name\s+of\s+(?:holder|employee))\s*[:#-]\s*(.+)$"),
    ),
    "date_of_birth": (
        ("date of birth", r"(?:date\s+of\s+birth|birth\s+date|dob)\s*[:#-]\s*(.+)$"),
    ),
    "id_number": (
        ("passport number", r"passport\s*(?:no|number|#)\s*[:#-]?\s*([A-Z0-9-]{5,24})"),
        ("identity number", r"(?:philid|national\s+id|identity|document)\s*(?:no|number|#)\s*[:#-]?\s*([A-Z0-9-]{5,30})"),
        ("license number", r"licen[cs]e\s*(?:no|number|#)\s*[:#-]?\s*([A-Z0-9-]{5,30})"),
    ),
    "address": (
        ("residential address", r"(?:residential|permanent|home|mailing)\s+address\s*[:#-]\s*(.+)$"),
        ("address", r"^address\s*[:#-]\s*(.+)$"),
    ),
    "employer": (
        ("employer", r"(?:employer|company|organization)\s*(?:name)?\s*[:#-]\s*(.+)$"),
    ),
    "monthly_net_income": (
        ("monthly net income", r"(?:monthly\s+net\s+(?:income|salary)|net\s+monthly\s+(?:income|salary))\s*[:#-]?\s*(?:PHP|PHP\s*₱|₱)?\s*([0-9][0-9, .]*)"),
    ),
    "net_pay": (
        ("net pay", r"(?:net\s+pay|take[ -]home\s+pay)\s*[:#-]?\s*(?:PHP|₱)?\s*([0-9][0-9, .]*)"),
    ),
    "expiry_date": (
        ("expiry date", r"(?:expiry|expiration|valid\s+until)\s*(?:date)?\s*[:#-]\s*(.+)$"),
    ),
}


def extract_facts(pages: list[PageText]) -> list[dict]:
    facts = []
    seen = set()
    for page in pages:
        for line in page.text.splitlines():
            plain_line = _plain(line)
            for kind, patterns in FACT_PATTERNS.items():
                for label, pattern in patterns:
                    match = re.search(pattern, plain_line, re.IGNORECASE)
                    if not match:
                        continue
                    raw_value = match.group(1).strip(" .,:;|-")
                    if kind in {"date_of_birth", "expiry_date"}:
                        value = _parse_date(raw_value)
                    elif kind in {"monthly_net_income", "net_pay"}:
                        value = _amount(raw_value)
                    else:
                        value = re.sub(r"\s+", " ", raw_value).strip()
                    if value in (None, ""):
                        continue
                    # Repeated headers/footers across a long document should not
                    # produce the same fact and alert on every page.
                    signature = (kind, str(value), page.document_id)
                    if signature not in seen:
                        seen.add(signature)
                        facts.append(_fact(kind, value, label, page, line))
                    break
    return facts


def _similarity(left: str, right: str) -> float:
    left_key, right_key = _key(left), _key(right)
    if not left_key or not right_key:
        return 0.0
    if left_key in right_key or right_key in left_key:
        return 1.0
    return SequenceMatcher(None, left_key, right_key).ratio()


def _issue(severity: str, code: str, title: str, message: str, facts: list[dict]) -> dict:
    sources = []
    seen = set()
    for fact in facts:
        source = fact.get("source") or {}
        signature = (source.get("document_id"), source.get("page"), source.get("excerpt"))
        if signature not in seen:
            seen.add(signature)
            sources.append(source)
    return {
        "severity": severity,
        "code": code,
        "title": title,
        "message": message,
        "sources": sources,
    }


def deduplicate_facts(facts: list[dict]) -> list[dict]:
    """Collapse repeated headers and legacy cached occurrences deterministically."""
    unique = []
    seen = set()
    for fact in facts:
        source = fact.get("source") or {}
        signature = (
            fact.get("kind"), str(fact.get("value")), source.get("document_id")
        )
        if signature not in seen:
            seen.add(signature)
            unique.append(fact)
    return unique


def compare_facts(profile: dict, facts: list[dict]) -> list[dict]:
    facts = deduplicate_facts(facts)
    grouped = defaultdict(list)
    for fact in facts:
        grouped[fact["kind"]].append(fact)
    issues = []

    profile_name = " ".join(filter(None, [profile.get("first_name"), profile.get("last_name")])).strip()
    for fact in grouped["full_name"]:
        if profile_name and _similarity(profile_name, fact["value"]) < 0.68:
            issues.append(_issue(
                "high", "name_profile_mismatch", "Name does not match the client profile",
                f'The document states “{fact["value"]}”, while the client profile states “{profile_name}”.',
                [fact],
            ))

    comparisons = (
        ("date_of_birth", "date_of_birth", "high", "Birth date differs from the client profile"),
        ("id_number", "id_number", "high", "Identity number differs from the client profile"),
        ("address", "address", "medium", "Address differs from the client profile"),
        ("employer", "employer", "medium", "Employer differs from the client profile"),
    )
    for kind, profile_key, severity, title in comparisons:
        expected = profile.get(profile_key)
        if not expected:
            continue
        for fact in grouped[kind]:
            matches = _key(expected) == _key(fact["value"]) if kind in {"date_of_birth", "id_number"} else _similarity(expected, fact["value"]) >= 0.64
            if not matches:
                issues.append(_issue(
                    severity, f"{kind}_profile_mismatch", title,
                    f'The document states “{fact["value"]}”, while the profile states “{expected}”.',
                    [fact],
                ))

    for kind, title, severity in (
        ("date_of_birth", "Different birth dates found", "high"),
        ("id_number", "Different identity numbers found", "high"),
        ("full_name", "Different client names found", "high"),
        ("address", "Different addresses found", "medium"),
        ("employer", "Different employers found", "medium"),
    ):
        values = grouped[kind]
        for index, left in enumerate(values):
            for right in values[index + 1:]:
                if left["source"]["document_id"] == right["source"]["document_id"]:
                    continue
                same = _key(left["value"]) == _key(right["value"]) if kind in {"date_of_birth", "id_number"} else _similarity(left["value"], right["value"]) >= 0.68
                if not same:
                    issues.append(_issue(
                        severity, f"{kind}_cross_document_mismatch", title,
                        f'Two documents state “{left["value"]}” and “{right["value"]}”. Verify which value is current.',
                        [left, right],
                    ))

    today = date.today().isoformat()
    for fact in grouped["expiry_date"]:
        if fact["value"] < today:
            issues.append(_issue(
                "high", "document_expired", "An analyzed document appears to be expired",
                f'The detected expiry date is {fact["value"]}. Confirm the date and request a current document.',
                [fact],
            ))

    for kind, label in (("monthly_net_income", "monthly net income"), ("net_pay", "net pay")):
        values = grouped[kind]
        for index, left in enumerate(values):
            for right in values[index + 1:]:
                if left["source"]["document_id"] == right["source"]["document_id"]:
                    continue
                baseline = max(float(left["value"]), float(right["value"]), 1.0)
                difference = abs(float(left["value"]) - float(right["value"])) / baseline
                if difference >= 0.20:
                    issues.append(_issue(
                        "medium", f"{kind}_variance", f"Different {label} amounts found",
                        f'Detected amounts are {left["value"]:,.2f} and {right["value"]:,.2f}. Check the pay periods and whether income is variable.',
                        [left, right],
                    ))

    unique = []
    signatures = set()
    for issue in issues:
        signature = (issue["code"], issue["message"], json.dumps(issue["sources"], sort_keys=True))
        if signature not in signatures:
            signatures.add(signature)
            unique.append(issue)
    severity_order = {"high": 0, "medium": 1, "info": 2}
    return sorted(unique, key=lambda issue: (severity_order.get(issue["severity"], 9), issue["title"]))


def calculate_dossier_score(facts: list[dict], issues: list[dict]) -> dict:
    """Return an explainable evidence score; never an automatic credit decision."""
    facts = deduplicate_facts(facts)
    coverage_weights = {
        "full_name": (15, "Client name found in a document"),
        "id_number": (15, "Identity number found"),
        "date_of_birth": (10, "Birth date found"),
        "address": (10, "Address evidence found"),
        "employer": (10, "Employer evidence found"),
        "income": (10, "Income evidence found"),
    }
    corroboration_weights = {
        "full_name": (6, "Name confirmed by multiple documents"),
        "id_number": (6, "Identity number confirmed by multiple documents"),
        "date_of_birth": (5, "Birth date confirmed by multiple documents"),
        "address": (5, "Address confirmed by multiple documents"),
        "employer": (4, "Employer confirmed by multiple documents"),
        "income": (4, "Comparable income confirmed by multiple documents"),
    }
    grouped = defaultdict(list)
    for fact in facts:
        kind = fact.get("kind")
        family = "income" if kind in {"monthly_net_income", "net_pay"} else kind
        grouped[family].append(fact)

    positives = []
    coverage = 0
    corroboration = 0
    for kind, (points, label) in coverage_weights.items():
        if grouped[kind]:
            coverage += points
            positives.append({"type": "coverage", "label": label, "points": points})

    for kind, (points, label) in corroboration_weights.items():
        value_documents = defaultdict(set)
        for fact in grouped[kind]:
            value = fact.get("value")
            if kind == "income":
                try:
                    normalized = str(round(float(value), -2))
                except (TypeError, ValueError):
                    normalized = str(value)
            else:
                normalized = _key(value)
            source = fact.get("source") or {}
            value_documents[normalized].add(source.get("document_id"))
        if any(len({doc_id for doc_id in doc_ids if doc_id is not None}) >= 2 for doc_ids in value_documents.values()):
            corroboration += points
            positives.append({"type": "corroboration", "label": label, "points": points})

    deductions = []
    seen_codes = set()
    deduction_total = 0
    for issue in issues:
        code = issue.get("code")
        if code in seen_codes:
            continue
        seen_codes.add(code)
        points = 12 if issue.get("severity") == "high" else 5
        deduction_total += points
        deductions.append({
            "label": issue.get("title") or "Document item requires review",
            "points": -points,
            "severity": issue.get("severity") or "medium",
        })
    deduction_total = min(deduction_total, 45)
    score = max(0, min(100, coverage + corroboration - deduction_total))
    if score >= 80:
        band = "strong"
        label = "Strong documentary consistency"
    elif score >= 60:
        band = "documented"
        label = "Documented — review remaining items"
    elif score >= 40:
        band = "limited"
        label = "Limited documentary evidence"
    else:
        band = "insufficient"
        label = "Insufficient documentary evidence"
    return {
        "score": score,
        "band": band,
        "label": label,
        "coverage_points": coverage,
        "corroboration_points": corroboration,
        "deduction_points": deduction_total,
        "positives": positives,
        "deductions": deductions,
        "automatic_credit_decision": False,
    }


def recommend_next_evidence(facts: list[dict], issues: list[dict]) -> list[dict]:
    """Suggest a short, factual next-document checklist for human review."""
    facts = deduplicate_facts(facts)
    kinds = {fact.get("kind") for fact in facts}
    recommendations = []
    seen = set()

    def add(priority, code, title, reason, examples, potential_points=0):
        if code in seen or len(recommendations) >= 5:
            return
        seen.add(code)
        recommendations.append({
            "priority": priority,
            "code": code,
            "title": title,
            "reason": reason,
            "examples": examples,
            "potential_points": potential_points,
        })

    issue_codes = {issue.get("code") for issue in issues}
    fact_kinds = {fact.get("kind") for fact in deduplicate_facts(facts)}
    if any(code in issue_codes for code in {
        "name_profile_mismatch", "full_name_cross_document_mismatch",
        "id_number_profile_mismatch", "id_number_cross_document_mismatch",
        "date_of_birth_profile_mismatch", "date_of_birth_cross_document_mismatch",
    }):
        add(
            "high", "clarify_identity", "Clarify the identity mismatch",
            "At least one core identity value differs. Ask the client to confirm the correct value before continuing.",
            ["Current government ID, front and back", "Second government ID or civil-registry document"],
        )
    if "document_expired" in issue_codes:
        add(
            "high", "replace_expired_document", "Request a current identity document",
            "An analyzed expiry date appears to be in the past.",
            ["Unexpired passport", "Unexpired PhilID or driver's license"],
        )
    if "id_number" not in kinds:
        add(
            "high", "missing_identity", "Request verifiable identity evidence",
            "No explicit identity number was found in the readable documents.",
            ["Government ID, front and back", "Passport identity page"], 15,
        )
    if "address" not in kinds or any(code in issue_codes for code in {"address_profile_mismatch", "address_cross_document_mismatch"}):
        add(
            "medium", "address_evidence", "Request recent proof of address",
            "The address is missing or differs between the profile and documents.",
            ["Utility bill", "Bank statement", "Lease or barangay certificate"], 10 if "address" not in kinds else 0,
        )
    if not ({"monthly_net_income", "net_pay"} & kinds) or any(code in issue_codes for code in {"monthly_net_income_variance", "net_pay_variance"}):
        add(
            "medium", "income_evidence", "Request comparable income evidence",
            "Income is missing or the detected amounts differ. Compare documents covering the same pay period and the same net/gross basis.",
            ["Last 3 payslips", "Last 3 bank statements", "Business income records"], 10 if not ({"monthly_net_income", "net_pay"} & kinds) else 0,
        )
    if "employer" not in kinds or any(code in issue_codes for code in {"employer_profile_mismatch", "employer_cross_document_mismatch"}):
        add(
            "medium", "employment_evidence", "Verify employment or business activity",
            "Employer evidence is missing or inconsistent with the profile.",
            ["Certificate of employment", "Recent employment contract", "Business registration or invoices"], 10 if "employer" not in kinds else 0,
        )

    document_ids = {
        (fact.get("source") or {}).get("document_id") for fact in facts
        if (fact.get("source") or {}).get("document_id") is not None
    }
    if len(document_ids) < 2:
        add(
            "low", "independent_corroboration", "Add one independent supporting document",
            "Important information currently comes from only one document.",
            ["Bank statement", "Employer certificate", "Proof of address"],
        )
    priority_order = {"high": 0, "medium": 1, "low": 2}
    return sorted(recommendations, key=lambda item: priority_order[item["priority"]])


def build_conditional_guidance(
    score_info: dict,
    facts: list[dict],
    issues: list[dict],
    recommendations: list[dict],
) -> dict:
    """Suggest a human decision path without approving or changing loan terms."""
    issue_codes = {issue.get("code") for issue in issues}
    fact_kinds = {fact.get("kind") for fact in deduplicate_facts(facts)}
    high_identity_codes = {
        "name_profile_mismatch", "full_name_cross_document_mismatch",
        "id_number_profile_mismatch", "id_number_cross_document_mismatch",
        "date_of_birth_profile_mismatch", "date_of_birth_cross_document_mismatch",
        "document_expired",
    }
    score = int(score_info.get("score") or 0)
    if issue_codes & high_identity_codes:
        status = "verification_hold"
        label = "Resolve identity verification before any decision"
        conditionally_eligible = False
        reason = "A core identity value is contradictory or an identity document appears expired. Special loan conditions must not replace identity verification."
    elif "id_number" not in fact_kinds or not ({"monthly_net_income", "net_pay"} & fact_kinds):
        status = "more_information_required"
        label = "Core evidence is required before any decision"
        conditionally_eligible = False
        reason = "Verified identity and comparable income evidence are required before standard or conditional approval can be considered."
    elif score < 40:
        status = "more_information_required"
        label = "More verified information is required"
        conditionally_eligible = False
        reason = "The documentary file is not complete enough to support either a standard or conditional review."
    elif score < 80 or any(issue.get("severity") == "medium" for issue in issues):
        status = "conditional_review"
        label = "Conditional approval may be considered after affordability review"
        conditionally_eligible = True
        reason = "The file contains useful evidence but still has limited corroboration or non-critical items to resolve."
    elif score >= 80 and not issues:
        status = "standard_review"
        label = "Standard human review"
        conditionally_eligible = True
        reason = "The documentary file is well supported and no explicit mismatch was detected. Affordability and loan terms still require review."
    else:
        status = "manual_review"
        label = "Manual exception review"
        conditionally_eligible = False
        reason = "The case does not fit a safe predefined path and requires a documented human assessment."

    conditions = []
    if "monthly_net_income_variance" in issue_codes or "net_pay_variance" in issue_codes:
        conditions.append("Calculate affordability using the lowest verified comparable net-income amount until the difference is explained.")
    if any(code in issue_codes for code in {"address_profile_mismatch", "address_cross_document_mismatch"}):
        conditions.append("Obtain a recent address document before disbursement.")
    if any(code in issue_codes for code in {"employer_profile_mismatch", "employer_cross_document_mismatch"}):
        conditions.append("Verify the current employer or business activity independently before disbursement.")
    fact_document_ids = {
        (fact.get("source") or {}).get("document_id") for fact in deduplicate_facts(facts)
        if (fact.get("source") or {}).get("document_id") is not None
    }
    if status == "conditional_review" and len(fact_document_ids) < 2:
        conditions.append("Request one independent supporting document before final approval.")
    if status == "conditional_review":
        conditions.append("Consider a smaller initial principal only after the proposed payment passes affordability checks; do not compensate with higher interest or hidden fees.")
        conditions.append("Match the repayment frequency to the client's verified income schedule.")
    if status in {"conditional_review", "standard_review"}:
        conditions.append("Record the officer's reasons and require explicit human approval before creating the loan contract.")

    return {
        "status": status,
        "label": label,
        "reason": reason,
        "conditionally_eligible": conditionally_eligible,
        "conditions": conditions[:5],
        "required_actions": [item["title"] for item in recommendations[:4]],
        "automatic_approval": False,
        "automatic_terms_change": False,
        "fallback": "manual_review",
    }


def _extract_pdf(document: dict, remaining_pages: int) -> tuple[list[PageText], dict]:
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise DocumentAnalysisError("PDF analysis is unavailable. Reinstall Lending Pro Freeware.") from exc
    path = document["file_path"]
    try:
        pdf = pdfium.PdfDocument(path)
    except Exception as exc:
        raise DocumentAnalysisError(f'Could not open “{document["description"]}” as a PDF.') from exc
    pages = []
    ocr_pages = 0
    original_page_count = len(pdf)
    page_limit = min(original_page_count, MAX_PAGES_PER_DOCUMENT, remaining_pages)
    truncated = original_page_count > page_limit
    try:
        for index in range(page_limit):
            page = pdf[index]
            text = ""
            try:
                text_page = page.get_textpage()
                text = _clean_text(text_page.get_text_range())
                text_page.close()
            except Exception:
                text = ""
            method, confidence = "embedded_text", 1.0
            if len(re.sub(r"\s+", "", text)) < MIN_TEXT_CHARACTERS:
                try:
                    bitmap = page.render(scale=2.2)
                    image = bitmap.to_pil()
                    recognized = recognize_document_page(image, f"page {index + 1}")
                    text = _clean_text(recognized["text"])
                    confidence = recognized["confidence"]
                    method = "ocr"
                    ocr_pages += 1
                    image.close()
                    bitmap.close()
                except (IdentityOcrError, OSError, ValueError):
                    text, confidence, method = "", 0.0, "unreadable"
            pages.append(PageText(
                int(document["id"]), document["description"], index + 1,
                text, method, confidence,
            ))
            page.close()
    finally:
        pdf.close()
    return pages, {"page_count": len(pages), "ocr_pages": ocr_pages, "truncated": truncated}


def _extract_image(document: dict, remaining_pages: int) -> tuple[list[PageText], dict]:
    pages = []
    truncated = False
    try:
        with Image.open(document["file_path"]) as source:
            frame_count = int(getattr(source, "n_frames", 1))
            page_limit = min(frame_count, MAX_PAGES_PER_DOCUMENT, remaining_pages)
            truncated = frame_count > page_limit
            for index in range(page_limit):
                source.seek(index)
                image = ImageOps.exif_transpose(source.copy()).convert("RGB")
                recognized = recognize_document_page(image, f"page {index + 1}")
                pages.append(PageText(
                    int(document["id"]), document["description"], index + 1,
                    _clean_text(recognized["text"]), "ocr", recognized["confidence"],
                ))
                image.close()
    except (UnidentifiedImageError, IdentityOcrError, OSError, ValueError) as exc:
        raise DocumentAnalysisError(f'Could not read “{document["description"]}” as an image.') from exc
    return pages, {"page_count": len(pages), "ocr_pages": len(pages), "truncated": truncated}


def analyze_documents(profile: dict, documents: list[dict]) -> dict:
    """Extract facts and produce a source-backed consistency report."""
    if not documents:
        raise DocumentAnalysisError("Select at least one PDF or image document.")
    pages = []
    document_summaries = []
    warnings = []
    for document in documents:
        path = os.path.realpath(str(document.get("file_path") or ""))
        extension = Path(path).suffix.lower()
        if extension not in SUPPORTED_EXTENSIONS:
            warnings.append(f'“{document.get("description") or Path(path).name}” was skipped because its format is not supported.')
            continue
        if not os.path.isfile(path):
            warnings.append(f'“{document.get("description") or Path(path).name}” could not be found.')
            continue
        if os.path.getsize(path) > MAX_DOCUMENT_BYTES:
            warnings.append(f'“{document.get("description") or Path(path).name}” exceeds the 40 MB analysis limit.')
            continue
        remaining = MAX_TOTAL_PAGES - len(pages)
        if remaining <= 0:
            warnings.append("The 120-page limit was reached; remaining documents were not analyzed.")
            break
        normalized = dict(document)
        normalized["file_path"] = path
        normalized["description"] = str(document.get("description") or Path(path).name)
        extracted, summary = (
            _extract_pdf(normalized, remaining)
            if extension == ".pdf" else _extract_image(normalized, remaining)
        )
        pages.extend(extracted)
        summary.update({"id": int(document["id"]), "name": normalized["description"]})
        document_summaries.append(summary)
        if summary["truncated"]:
            warnings.append(f'“{normalized["description"]}” was truncated at the configured page limit.')

    if not pages:
        raise DocumentAnalysisError("No supported document page could be analyzed.")
    facts = deduplicate_facts(extract_facts(pages))
    issues = compare_facts(profile, facts)
    readable_pages = sum(1 for page in pages if page.text.strip())
    ocr_confidences = [page.confidence for page in pages if page.method == "ocr" and page.text.strip()]
    summary = {
        "documents_analyzed": len(document_summaries),
        "pages_analyzed": len(pages),
        "readable_pages": readable_pages,
        "ocr_pages": sum(1 for page in pages if page.method == "ocr"),
        "average_ocr_confidence": round(sum(ocr_confidences) / len(ocr_confidences), 3) if ocr_confidences else None,
        "facts_extracted": len(facts),
        "high_issues": sum(1 for issue in issues if issue["severity"] == "high"),
        "medium_issues": sum(1 for issue in issues if issue["severity"] == "medium"),
        "status": "review_required" if issues else "no_mismatch_detected",
    }
    summary["dossier_reliability"] = calculate_dossier_score(facts, issues)
    summary["recommendations"] = recommend_next_evidence(facts, issues)
    summary["conditional_guidance"] = build_conditional_guidance(
        summary["dossier_reliability"], facts, issues, summary["recommendations"]
    )
    return {
        "analyzer_version": ANALYZER_VERSION,
        "summary": summary,
        "documents": document_summaries,
        "facts": facts,
        "issues": issues,
        "warnings": warnings,
        "created_at": datetime.now().isoformat(),
    }
