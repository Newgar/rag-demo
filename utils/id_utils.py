import hashlib


def normalize_text(value: str) -> str:
    """Normalize text to keep ID generation stable."""
    return " ".join(value.strip().split())


def build_stable_document_id(user_id: str, source: str, text: str) -> str:
    """Generate deterministic ID for idempotent imports."""
    payload = f"{user_id}|{source}|{normalize_text(text)}"
    digest = hashlib.sha1(payload.encode("utf-8")).hexdigest()
    return f"doc_{digest}"
