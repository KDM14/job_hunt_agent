import json
import logging
import os
import random
import time
from typing import Optional

import requests


logger = logging.getLogger(__name__)


def ollama_preflight_error() -> Optional[str]:
    """
    If LLM_BACKEND is ollama, verify the daemon responds before running the full pipeline.
    Set SKIP_OLLAMA_CHECK=1 to bypass (e.g. advanced setups).
    Returns an error message string if not ready, else None.
    """
    if os.getenv("SKIP_OLLAMA_CHECK", "").strip().lower() in ("1", "true", "yes"):
        return None
    backend = os.getenv("LLM_BACKEND", "ollama").lower().strip()
    if backend != "ollama":
        return None
    ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
    try:
        session = requests.Session()
        session.trust_env = False
        r = session.get(f"{ollama_url}/api/tags", timeout=5)
        r.raise_for_status()
        data = r.json() or {}
        names = []
        for m in data.get("models") or []:
            if isinstance(m, dict) and m.get("name"):
                names.append(m["name"])
            elif isinstance(m, str):
                names.append(m)

        def _model_available(want: str, installed: list) -> bool:
            want = (want or "").strip()
            for n in installed:
                if n == want or n.startswith(want + ":") or n.startswith(want + "-"):
                    return True
            return False

        if not names:
            return (
                "Ollama is running but no models are installed yet.\n"
                f"Run: ollama pull {model}"
            )
        if not _model_available(model, names):
            return (
                f"Ollama is up but model '{model}' was not found. Installed: {', '.join(names[:5])}.\n"
                f"Run: ollama pull {model}"
            )
        return None
    except requests.exceptions.ConnectionError:
        return (
            "Ollama is not running (connection refused). Resume tailoring requires the local API.\n\n"
            "Do this, then run main.py again:\n"
            "  1) Open the **Ollama** app from Applications, OR run in a terminal: ollama serve\n"
            "  2) Verify: curl http://127.0.0.1:11434/api/tags\n"
            "  3) Pull your model if needed: ollama pull llama3.1:8b\n\n"
            "Keep the terminal or app running while python main.py runs."
        )
    except Exception as e:
        return f"Ollama preflight failed ({ollama_url}): {e}"


def _with_retries(fn, *, attempts: int = 3, base_delay: float = 1.0):
    last = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:
            last = e
            sleep = base_delay * (2**i) + random.random() * 0.25
            logger.warning("Retrying LLM call (%s/%s) after error: %s", i + 1, attempts, e)
            time.sleep(sleep)
    raise last


def generate_text(prompt: str, *, system: Optional[str] = None) -> str:
    """
    Free/default backend: local Ollama (no API key).
    Requires: Ollama installed and running on http://127.0.0.1:11434

    Env:
      LLM_BACKEND=ollama
      OLLAMA_MODEL=llama3.1:8b (or any model you pulled)
      OLLAMA_URL=http://127.0.0.1:11434
    """
    backend = os.getenv("LLM_BACKEND", "ollama").lower().strip()
    if backend != "ollama":
        raise ValueError(f"Unsupported LLM_BACKEND={backend}. Use 'ollama' for free local runs.")

    # IMPORTANT: Many environments have HTTP(S)_PROXY set; requests may route even localhost traffic
    # through a proxy unless NO_PROXY is configured. We explicitly disable proxy usage here.
    ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "llama3.1:8b")

    full_prompt = prompt if not system else f"{system.strip()}\n\n{prompt.strip()}"

    def call():
        session = requests.Session()
        session.trust_env = False  # ignore HTTP_PROXY/HTTPS_PROXY for localhost
        r = session.post(
            f"{ollama_url}/api/generate",
            json={
                "model": model,
                "prompt": full_prompt,
                "stream": False,
                "options": {"temperature": 0.2},
            },
            timeout=300,
        )
        # Ollama returns 404 with a JSON body when the model is missing.
        if r.status_code == 404:
            try:
                err = (r.json() or {}).get("error", "")
            except Exception:
                err = ""
            if "not found" in (err or "").lower() and "model" in (err or "").lower():
                raise FileNotFoundError(
                    f"Ollama model '{model}' not found. Run: ollama pull {model}"
                )
        r.raise_for_status()
        data = r.json()
        return data.get("response", "") or ""

    try:
        return _with_retries(call, attempts=3, base_delay=1.0).strip()
    except requests.exceptions.ConnectionError as e:
        raise ConnectionError(
            "Ollama is not reachable. Install + start it, then pull a model.\n"
            "Example:\n"
            "  brew install ollama\n"
            "  ollama serve\n"
            "  ollama pull llama3.1:8b\n"
            "Then rerun."
        ) from e

