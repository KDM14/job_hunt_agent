import logging
from config import config

logger = logging.getLogger(__name__)

from llm.client import generate_text

def generate_cover_letter(job_title: str, company_name: str, jd_text: str, tailored_resume: str) -> str:
    """
    Uses free local LLM (Ollama) to generate a tailored cover letter.
    """
    prompt = f"""Write a compelling, personalized cover letter for {config.my_name} applying to the role of {job_title} at {company_name}. 
Use the following resume:
{tailored_resume}

Reference specific things from this JD:
{jd_text}

Tone: professional but human. 
Length: 3 paragraphs. 
Do NOT use clichés like 'I am writing to express my interest'. Start with a strong hook.
Output ONLY the text of the cover letter.
"""

    try:
        return generate_text(prompt).strip()
        
    except Exception as e:
        logger.error("Error calling free local LLM for cover letter generation: %s", e)
        return ""
