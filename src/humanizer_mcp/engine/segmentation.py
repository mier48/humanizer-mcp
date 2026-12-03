from bisect import bisect_right
from dataclasses import dataclass
from itertools import pairwise
from unicodedata import normalize

import regex

from .document import Document
from .protection import Range

WORD = regex.compile(r"\p{L}[\p{L}\p{M}]*(?:[’'\u2010-]\p{L}[\p{L}\p{M}]*)*")
BOUNDARY = regex.compile(r"[.!?…]+")
ABBREVIATION = regex.compile(
    r"(?i)(?:^|[^\w])(?:p\.[ \t]*ej\.|p\. ej\.|e\.g\.|i\.e\.|EE\.[ \t]*UU\.|"
    r"EE\.|UU\.|Srs?\.|Sras?\.|Dr(?:a|s)?\.|Ing\.|Ud(?:s)?\.|"
    r"Mr\.|Mrs\.|Ms\.|Prof\.|St\.|Sect?\.|Fig\.|vol\.|núm\.|no\.|vs\.|etc\.)$"
)
INITIAL = regex.compile(r"(?:^|[^\w])\p{Lu}\.$")
ABBR_PREFIX = regex.compile(r"(?i)(?:^|[^\w])(?:p|e|i)\.$")
ABBR_TAIL = regex.compile(r"(?i)^[ \t]*(?:ej|g|e)\.")
ACRONYM_TAIL = regex.compile(r"^\p{Lu}\.")


@dataclass(frozen=True, slots=True)
class Word:
    text: str
    key: str
    span: Range


@dataclass(frozen=True, slots=True)
class Paragraph:
    span: Range
    words: tuple[Word, ...]


@dataclass(frozen=True, slots=True)
class Sentence:
    span: Range
    words: tuple[Word, ...]
    paragraph_index: int


@dataclass(frozen=True, slots=True)
class Prose:
    paragraphs: tuple[Paragraph, ...]
    sentences: tuple[Sentence, ...]
    words: tuple[Word, ...]


def words(text: str, offset: int = 0) -> tuple[Word, ...]:
    return tuple(
        Word(
            match[0],
            normalize("NFC", match[0]).casefold().replace("’", "'"),
            Range(offset + match.start(), offset + match.end()),
        )
        for match in WORD.finditer(text)
    )


def _breaks(original: str, start: int, end: int) -> bool:
    if original[start:end] != ".":
        return True
    previous = original[max(0, end - 20) : end]
    following = original[end : end + 16]
    if following and start and original[start - 1].isdigit() and following[0].isdigit():
        return False
    if ABBREVIATION.search(previous) and following.strip():
        return False
    if INITIAL.search(previous) and (
        ACRONYM_TAIL.match(following) or regex.match(r"^[ \t]+\p{Lu}\p{Ll}", following)
    ):
        return False
    return not (ABBR_PREFIX.search(previous) and ABBR_TAIL.match(following))


def build_prose(document: Document) -> Prose:
    tokens = words(document.view)
    positions = [word.span.start for word in tokens]
    paragraphs: list[Paragraph] = []
    sentences: list[Sentence] = []
    word_start = 0
    for start, end in pairwise(document.paragraph_starts):
        word_end = bisect_right(positions, end - 1, lo=word_start)
        if word_end == word_start:
            continue
        paragraphs.append(Paragraph(Range(start, end), tokens[word_start:word_end]))
        sentence_start = start
        paragraph_index = len(paragraphs) - 1
        for match in BOUNDARY.finditer(document.view, start, end):
            if not _breaks(document.text, *match.span()):
                continue
            cut = bisect_right(positions, match.end() - 1, lo=word_start, hi=word_end)
            if cut > word_start:
                sentences.append(
                    Sentence(
                        Range(sentence_start, match.end()), tokens[word_start:cut], paragraph_index
                    )
                )
                word_start = cut
            sentence_start = match.end()
        if word_end > word_start:
            sentences.append(
                Sentence(Range(sentence_start, end), tokens[word_start:word_end], paragraph_index)
            )
        word_start = word_end
    return Prose(tuple(paragraphs), tuple(sentences), tokens)
