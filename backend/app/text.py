"""Text helpers: HTML to plain text, normalization and content hashing."""

import hashlib
import html
import re
import unicodedata
from html.parser import HTMLParser

# Tags that end a line of text, so "<li>Python</li><li>SQL</li>" does not become "PythonSQL".
_BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def html_to_text(raw_html: str) -> str:
    """Strip tags, keep line breaks between blocks, collapse extra blank space."""
    parser = _TextExtractor()
    parser.feed(raw_html)
    text = html.unescape("".join(parser.parts))
    lines = (re.sub(r"[ \t\xa0]+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def normalize(text: str) -> str:
    """Lowercase, remove accents and collapse whitespace.

    Used only for hashing: two postings that differ just in case, accents or
    spacing get the same hash.
    """
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text).strip().lower()


def content_hash(title: str, company: str | None, description: str) -> str:
    """SHA-256 hex digest of the normalized job content (64 characters)."""
    joined = "\x1f".join(normalize(part or "") for part in (title, company, description))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()
