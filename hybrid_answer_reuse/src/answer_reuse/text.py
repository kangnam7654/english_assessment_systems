"""Plain-text cleanup and tokenization shared by every retriever."""

import html
import re
from html.parser import HTMLParser

_TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
_URL = re.compile(r"https?://\S+|www\.\S+")
_SPACE = re.compile(r"\s+")


class _TextExtractor(HTMLParser):
    """Collect visible text from Stack Exchange post HTML."""

    _BLOCK_TAGS = {"p", "br", "li", "blockquote", "pre", "h1", "h2", "h3", "div", "hr"}

    def __init__(self) -> None:
        """Start with an empty text buffer."""
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Insert a space at block boundaries so words do not run together.

        Args:
            tag: Lower-case HTML tag name.
            attrs: Tag attributes, unused.
        """
        if tag in self._BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        """Insert a space after block elements.

        Args:
            tag: Lower-case HTML tag name.
        """
        if tag in self._BLOCK_TAGS:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        """Keep text nodes.

        Args:
            data: Decoded text between tags.
        """
        self.parts.append(data)


def html_to_text(markup: str) -> str:
    """Convert post HTML to single-spaced plain text without URLs.

    URLs are removed because a question body can link the question it duplicates,
    which would leak the evaluation label into the search text.

    Args:
        markup: HTML body as stored in the Stack Exchange dump.

    Returns:
        Visible text with whitespace collapsed.
    """
    parser = _TextExtractor()
    parser.feed(markup)
    parser.close()
    text = html.unescape("".join(parser.parts))
    text = _URL.sub(" ", text)
    return _SPACE.sub(" ", text).strip()


def tokenize(text: str) -> list[str]:
    """Split text into lower-case word tokens for BM25.

    Stop words are kept on purpose: many English-learner questions are about
    function words such as "a", "the", "on" or "at", and BM25's IDF already
    lowers the weight of very common words.

    Args:
        text: Any plain text.

    Returns:
        Tokens in order of appearance; apostrophe forms such as "don't" stay whole.
    """
    return _TOKEN.findall(text.lower())
