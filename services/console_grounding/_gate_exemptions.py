"""Reference and social-language exceptions used by the truth gate."""

from __future__ import annotations

import re

_URL_SPAN_RE = re.compile(r"https?://\S+")


def _without_url_spans(text: str) -> str:
    """Assess surrounding prose without treating URL paths as factual claims."""
    return _URL_SPAN_RE.sub(" ", text).strip()


def _is_project_like_org_mention(sentence: str, org_phrase: str) -> bool:
    """Return True when an ORG-like phrase is used as a project or event reference."""
    sent_lower = sentence.lower()
    org_lower = org_phrase.lower().strip()
    if not org_lower:
        return False
    if "project" in sent_lower and re.search(rf"\b{re.escape(org_lower)}\s+project\b", sent_lower):
        return True
    _EVENT_KEYWORDS = {"challenge", "summit", "conference", "forum", "hackathon", "competition", "congress", "symposium"}
    if any(kw in sent_lower for kw in _EVENT_KEYWORDS):
        return True
    return False


def _is_likely_false_positive_org(org_phrase: str) -> bool:
    """Return True when an ORG phrase is likely a formatting artifact or tag."""
    if not org_phrase:
        return False
    norm = org_phrase.strip().lower()
    if "\n" in org_phrase or "/" in org_phrase:
        return True
    if re.fullmatch(r"dm(s)?", norm):
        return True
    if norm in {"direct message", "direct messages"}:
        return True
    if re.fullmatch(r"dm\s+exchange", norm):
        return True
    if re.fullmatch(r"direct message\s+exchange", norm):
        return True
    if re.search(r"\b(?:comment|reply|reach out|message|send|drop|leave)\s+(?:or\s+)?(?:a\s+)?dm\b", norm):
        return True
    if re.search(r"\b(?:comment|reply|reach out|message|send|drop|leave)\s+(?:or\s+)?(?:a\s+)?direct message\b", norm):
        return True
    if re.search(r"\b(?:earn|get|cause|prompt|start|spark|invite)\s+(?:a\s+)?dm\s+exchange\b", norm):
        return True
    if re.search(r"\b(?:earn|get|cause|prompt|start|spark|invite)\s+(?:a\s+)?direct message\s+exchange\b", norm):
        return True
    return False


def _is_valid_social_cta_sentence(sentence: str) -> bool:
    """Return True for standard social CTA wording like 'DM' or 'Send a DM'."""
    text = sentence.lower()
    if "dm" not in text and "direct message" not in text:
        return False
    patterns = [
        r"\bcomment\s+or\s+(?:a\s+)?dm\b",
        r"\bcomment\s+or\s+(?:a\s+)?direct message\b",
        r"\bdm\s+['\"][^'\"]+['\"]",
        r"\bdm\s+exchange\b",
        r"\bdirect message\s+exchange\b",
        r"\b(?:causes?|creates?|starts?|sparks?|drives?|gets?|earns?)\s+(?:a\s+)?dm\s+exchange\b",
        r"\b(?:causes?|creates?|starts?|sparks?|drives?|gets?|earns?)\s+(?:a\s+)?direct message\s+exchange\b",
        r"\b(?:send|drop|leave|reply|message|reach out|reach out to|hit me up)\s+(?:me\s+)?(?:a\s+)?dm\b",
        r"\b(?:send|drop|leave|reply|message|reach out|reach out to|hit me up)\s+(?:me\s+)?(?:a\s+)?dm\s+['\"][^'\"]+['\"]",
        r"\b(?:send|drop|leave|reply|message|reach out|reach out to)\s+(?:a\s+)?direct message\b",
        r"\bdirect message\s+['\"][^'\"]+['\"]",
        r"\b(?:reply|message|reach out)\s+with\s+dm\b",
        r"\b(?:reply|response|conversation|lead)\s+(?:through|via|with)\s+(?:a\s+)?dm\b",
    ]
    return any(re.search(pattern, text) for pattern in patterns)
