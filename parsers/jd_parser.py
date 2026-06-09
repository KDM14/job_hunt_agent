from bs4 import BeautifulSoup
import re

def clean_jd_text(html_text: str) -> str:
    """
    Cleans up JD text, removing HTML tags and excessive whitespace.
    """
    if not html_text:
        return ""
        
    # Remove HTML tags if present
    soup = BeautifulSoup(html_text, "html.parser")
    text = soup.get_text(separator="\n")
    
    # Remove multiple spaces/newlines
    text = re.sub(r'\n+', '\n', text)
    text = re.sub(r' +', ' ', text)
    
    return text.strip()

EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")


def extract_emails(text: str) -> list[str]:
    """
    Extracts email addresses from a JD text.
    Returns unique emails preserving first-seen order.
    """
    if not text:
        return []
    seen = set()
    out: list[str] = []
    for m in EMAIL_RE.finditer(text):
        e = m.group(0).strip()
        el = e.lower()
        if el in seen:
            continue
        seen.add(el)
        out.append(e)
    return out


def extract_key_info(text: str) -> dict:
    """
    Optional helper function. We will mostly rely on Claude to extract key info,
    but we could do simple regex matching here if needed.
    """
    return {
        "text": text
    }
