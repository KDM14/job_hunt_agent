import json
import logging
import re
from collections import Counter
from config import config
from json_repair import repair_json

logger = logging.getLogger(__name__)

from llm.client import generate_text


def _extract_json(text_response: str) -> dict:
    """
    Attempts to extract a JSON object from Claude output.
    Accepts raw JSON or fenced ```json blocks.
    """
    t = (text_response or "").strip()
    if t.startswith("```"):
        # strip any fenced code blocks
        t = t.strip("`")
        # If it started with ```json, remove first line
        if "\n" in t:
            first, rest = t.split("\n", 1)
            if first.strip().lower().startswith("json"):
                t = rest
    # best effort: find first { ... last }
    start = t.find("{")
    end = t.rfind("}")
    if start != -1 and end != -1 and end > start:
        t = t[start : end + 1]
    
    try:
        return json.loads(t, strict=False)
    except json.JSONDecodeError:
        # Fallback to json-repair
        try:
            repaired = repair_json(t, return_objects=True)
            if isinstance(repaired, dict):
                return repaired
            return {}
        except Exception as e:
            logger.error("Failed to parse JSON even after cleanup. Error: %s", e)
            return {}


_WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+.#/-]{1,}")


def _keywords(text: str) -> Counter:
    words = [w.lower() for w in _WORD_RE.findall(text or "")]
    stop = {"the", "and", "with", "for", "to", "in", "of", "a", "an", "on", "as", "at", "by", "is", "are"}
    words = [w for w in words if w not in stop and len(w) > 2]
    return Counter(words)


def _score_match(jd_text: str, resume_text: str) -> int:
    jd = _keywords(jd_text)
    rs = _keywords(resume_text)
    if not jd:
        return 0
    overlap = sum(min(jd[k], rs.get(k, 0)) for k in jd.keys())
    denom = sum(jd.values())
    return int(round(100 * (overlap / max(denom, 1))))

def tailor_resume(jd_text: str, base_resume_text: str) -> dict:
    """
    Calls Claude to analyze the JD and rewrite the resume.
    Returns a dictionary containing the tailored resume and match scores.
    """
    system_prompt = """You are a senior technical recruiter and resume expert with 15 years of experience in IT hiring. Your job is to rewrite a candidate's resume to be a perfect match for a specific job description, while keeping all information truthful and accurate. Focus on: ATS keyword optimization, quantified achievements, relevant skill prominence, and professional impact.

Always respond ONLY with a valid JSON object matching the requested schema. Do not wrap it in markdown blockquotes, just raw JSON."""

    user_prompt = f"""Here is the job description:
{jd_text}

Here is the candidate's current resume:
{base_resume_text}

Rewrite the resume to maximize match with this JD. 
Return ONLY JSON with the following exact keys:
- "tailored_resume": (string, the full resume text nicely formatted with newlines and bullet points)
- "match_score_before": (integer 0-100)
- "match_score_after": (integer 0-100)
- "keywords_added": (list of strings)
- "skills_gap": (list of missing skills)
- "recommendations": (list of strings, improvements made)
"""

    try:
        before = _score_match(jd_text, base_resume_text)
        text_response = generate_text(user_prompt, system=system_prompt)
        result = _extract_json(text_response)

        result.setdefault("match_score_before", before)
        tailored = result.get("tailored_resume") or ""
        result.setdefault("match_score_after", _score_match(jd_text, tailored) if tailored else before)
        result.setdefault("keywords_added", [])
        result.setdefault("skills_gap", [])
        result.setdefault("recommendations", [])
        return result
    except Exception as e:
        logger.error("Error calling free local LLM for resume tailoring: %s", e)
        return None
