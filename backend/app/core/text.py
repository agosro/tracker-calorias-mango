import unicodedata


def normalize(text: str) -> str:
    """Quita tildes, mayúsculas y espacios de más, para comparar textos."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(plain.lower().split())
