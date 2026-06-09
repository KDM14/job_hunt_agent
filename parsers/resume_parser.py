import os
import pdfplumber


def parse_resume(file_path: str) -> str:
    """
    Reads a PDF or DOCX file and returns its text content.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Resume file not found at {file_path}")

    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == '.pdf':
        return parse_pdf(file_path)
    elif ext == '.docx':
        return parse_docx(file_path)
    else:
        raise ValueError(f"Unsupported resume format: {ext}. Only .pdf and .docx are supported.")

def parse_pdf(file_path: str) -> str:
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            extracted = page.extract_text()
            if extracted:
                text += extracted + "\n"
    return text.strip()

def parse_docx(file_path: str) -> str:
    """
    Uses the `python-docx` package.
    Note: Some Anaconda environments install a different `docx` module that breaks imports.
    We import lazily and validate we got the right library.
    """
    try:
        from docx import Document  # python-docx
    except Exception as e:
        raise ImportError(
            "Failed to import python-docx. Make sure you're running with the project venv:\n"
            "  ./venv/bin/python main.py\n"
            "and that `python-docx` is installed in that venv."
        ) from e

    doc = Document(file_path)
    full_text = []
    for para in doc.paragraphs:
        full_text.append(para.text)
    return '\n'.join(full_text).strip()
