from dataclasses import dataclass
from hashlib import sha256
from itertools import pairwise
from re import sub

import regex
from markdown_it import MarkdownIt
from markdown_it.token import Token

from ..contracts import Format, InputFormat
from .protection import (
    COMMAND_LINE,
    HTML_TAG,
    LINE_END,
    MD_EMPHASIS,
    MD_ESCAPE,
    MD_HINT,
    MD_LINK,
    MD_PREFIX,
    PATTERN_TIMEOUT,
    Protected,
    Range,
    code_spans,
    group_by_reason,
    html_spans,
    lexical_spans,
    merge,
    pattern_spans,
    protect,
    regex_limit_error,
)

MARKDOWN = MarkdownIt("commonmark", {"html": True, "maxNesting": 100}).enable(
    ["table", "strikethrough"]
)
OPAQUE = {
    "fence": "code_block",
    "code_block": "code_block",
    "html_block": "html",
    "table_open": "table",
    "blockquote_open": "block_quote",
    "heading_open": "heading",
    "hr": "markdown_delimiter",
}
FENCE = regex.compile(r"^[ \t]*(`{3,}|~{3,})")
MATH_MARKER = regex.compile(r"^[ \t]*(\$\$|\\\[)[ \t]*$")
INLINE_COMPLEXITY = regex.compile(r"[\[\]()*_~<>]")
MATH_LINE = regex.compile(r"^[ \t]*\$\$[^\r\n]{1,2048}\$\$[ \t]*$")
CONTROL = regex.compile(r"[\u200b\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")
HAS_LETTER = regex.compile(r"\p{L}")
BOM = "\ufeff"


@dataclass(frozen=True, slots=True)
class Document:
    text: str
    format: Format
    sha256: str
    protected: tuple[Protected, ...]
    groups: dict[str, list[Range]]
    view: str
    structure: tuple[str, ...]
    paragraph_starts: tuple[int, ...]

    def editable(self) -> list[Range]:
        """Source ranges suitable for replacement, with indentation and adjacent gaps intact."""
        ranges: list[Range] = []
        start = 0
        for split in (*self.protected, protect(len(self.text), len(self.text), "")):
            gap = self.text[start : split.span.start]
            if HAS_LETTER.search(gap):
                ranges.append(
                    Range(
                        start + len(gap) - len(gap.lstrip()),
                        start + len(gap.rstrip()),
                    )
                )
            start = split.span.end
        return ranges


def digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def resolve_format(text: str, requested: InputFormat) -> Format:
    if requested != "auto":
        return requested
    if MD_HINT.search(text.replace("\r\n", "\n").replace("\r", "\n"), timeout=PATTERN_TIMEOUT) or (
        MD_EMPHASIS.search(text, timeout=PATTERN_TIMEOUT)
    ):
        return "markdown"
    if regex.search(r"(?m)^(?: {4}|\t)\S|^(?:\={2,}|-{2,})[ \t]*\r?$", text):
        return "markdown"
    return "plain"


def _lines(text: str) -> list[int]:
    offsets = [0, *(match.end() for match in LINE_END.finditer(text))]
    if offsets[-1] != len(text):
        offsets.append(len(text))
    return offsets


def _opaque_source(lines: list[str], offsets: list[int], fmt: Format) -> list[Protected]:
    spans: list[Protected] = []
    if lines and lines[0].removeprefix(BOM).strip() == "---":
        closing = next(
            (i for i in range(1, len(lines)) if lines[i].strip() in {"---", "..."}), None
        )
        looks_like_yaml = len(lines) > 1 and bool(regex.match(r"\s*[\w-]+[ \t]*:", lines[1]))
        if closing is not None or looks_like_yaml:
            stop = closing + 1 if closing is not None else len(lines)
            spans.append(protect(0, offsets[stop], "front_matter"))

    marker: tuple[str, int, str] | None = None
    markdown_fence: str | None = None
    existing = spans[0].span.end if spans else 0
    for i, original in enumerate(lines):
        if offsets[i] < existing:
            continue
        line = original.removeprefix(BOM).rstrip("\r\n")
        if marker is not None:
            delimiter, opening, reason = marker
            content = line.strip()
            if content and (
                (
                    reason == "code_block"
                    and len(content) >= len(delimiter)
                    and content == delimiter[0] * len(content)
                )
                or (reason == "math_block" and content == delimiter)
            ):
                spans.append(protect(opening, offsets[i + 1], reason))
                marker = None
            continue
        if fmt == "markdown" and markdown_fence is not None:
            content = line.strip()
            if (
                content
                and content == markdown_fence[0] * len(content)
                and len(content) >= len(markdown_fence)
            ):
                markdown_fence = None
            continue
        if fence := FENCE.match(line):
            if fmt == "markdown":
                markdown_fence = fence[1]
            else:
                marker = (fence[1], offsets[i], "code_block")
        elif math := MATH_MARKER.fullmatch(line):
            marker = ("\\]" if math[1] == "\\[" else "$$", offsets[i], "math_block")
        elif MATH_LINE.fullmatch(line):
            spans.append(protect(offsets[i], offsets[i + 1], "math_block"))
    if marker is not None:
        spans.append(protect(marker[1], offsets[-1], marker[2]))
    return spans


def _markdown_spans(
    text: str, offsets: list[int], opaque: list[Protected]
) -> tuple[list[Protected], tuple[str, ...], set[int]]:
    # Keep line maps stable while hiding YAML and standalone formula blocks from Markdown.
    slices: list[str] = []
    pos = 0
    for item in opaque:
        slices.extend(
            (
                text[pos : item.span.start],
                sub(r"[^\r\n]", " ", text[item.span.start : item.span.end]),
            )
        )
        pos = item.span.end
    slices.append(text[pos:])
    source = "".join(slices).removeprefix(BOM)
    # The parser silently drops lines at excessive nesting. A full-document fallback is
    # safer than trusting the leftover regional offsets when nesting hits the limit.
    if any(len(INLINE_COMPLEXITY.findall(line)) > 1024 for line in LINE_END.split(source)):
        return [protect(0, len(text), "ambiguous_markdown")], ("opaque",), {0}
    env: dict[str, object] = {}
    tokens = MARKDOWN.parse(source, env)
    if any(token.level >= MARKDOWN.options["maxNesting"] - 2 for token in tokens):
        return [protect(0, len(text), "ambiguous_markdown")], ("opaque",), {0}

    spans: list[Protected] = []
    signature: list[str] = []
    paragraphs: set[int] = {0}

    def source_range(lines: list[int]) -> Range:
        start, end = lines
        return Range(offsets[min(start, len(offsets) - 1)], offsets[min(end, len(offsets) - 1)])

    for token in tokens:
        if token.type == "inline":
            signature.extend(
                f"inline:{child.type}:{child.tag}:{child.markup}"
                for child in token.children or []
                if child.type not in {"text", "text_special"}
            )
            if token.map:
                region = source_range(token.map)
                paragraphs.add(region.start)
                spans.extend(_inline_spans(text[region.start : region.end], region.start, token))
        else:
            signature.append(
                f"{token.type}:{token.tag}:{token.markup}:{token.nesting}:{token.level}"
            )
            if token.map and token.type in OPAQUE:
                region = source_range(token.map)
                spans.append(protect(region.start, region.end, OPAQUE[token.type]))
                paragraphs.update((region.start, region.end))

    # markdown-it stores definition source maps in the parse environment.
    references = env.get("references")
    if isinstance(references, dict):
        for reference in references.values():
            if isinstance(reference, dict) and isinstance(reference.get("map"), list):
                region = source_range(reference["map"])
                spans.append(protect(region.start, region.end, "link"))
    return spans, tuple(signature), paragraphs


def _inline_spans(raw: str, offset: int, token: Token) -> list[Protected]:
    kinds = [child.type for child in token.children or []]
    code = code_spans(raw, offset)
    links = pattern_spans(raw, MD_LINK, "link", offset)
    emphasis = pattern_spans(raw, MD_EMPHASIS, "emphasis", offset)
    escaped_delimiters = regex.search(r"\\[\[\]()`]", raw)
    uncertain = (
        "html_inline" in kinds
        or (
            escaped_delimiters is not None
            and any(kind in kinds for kind in ("link_open", "image", "code_inline"))
        )
        or kinds.count("code_inline") != len(code)
        or (
            kinds.count("link_open") + kinds.count("image") > len(links)
            and not pattern_spans(raw, HTML_TAG, "html", offset)
        )
        or sum(kinds.count(kind) for kind in ("em_open", "strong_open", "s_open")) > len(emphasis)
    )
    if uncertain:
        return [protect(offset, offset + len(raw), "ambiguous_inline")]
    return [*code, *links, *emphasis, *pattern_spans(raw, MD_ESCAPE, "markdown_escape", offset)]


def _line_spans(lines: list[str], offsets: list[int], fmt: Format) -> list[Protected]:
    spans: list[Protected] = []
    for i, raw in enumerate(lines):
        offset = offsets[i]
        start = offset + int(raw.startswith(BOM))
        line = raw.removeprefix(BOM).rstrip("\r\n")
        if offset + len(raw) > start + len(line):
            spans.append(protect(start + len(line), offset + len(raw), "line_ending"))
        command = COMMAND_LINE.match(line)
        if command or (fmt == "plain" and HTML_TAG.search(line)):
            spans.append(protect(start, start + len(line), "command" if command else "html"))
            continue
        if fmt == "plain":
            spans.extend(code_spans(line, start))
            spans.extend(pattern_spans(line, MD_LINK, "link", start))
        if fmt == "markdown" and (prefix := MD_PREFIX.match(line)):
            spans.append(protect(start, start + prefix.end(), "markdown_prefix"))
        if fmt == "markdown" and (line.endswith("  ") or line.endswith("\\")):
            marker = len(line.rstrip(" ")) if line.endswith("  ") else len(line) - 1
            spans.append(protect(start + marker, start + len(line), "markdown_delimiter"))
        if fmt == "markdown" and regex.match(r"^ {0,3}\[[^\]\r\n]{1,512}\]:", line):
            spans.append(protect(start, start + len(line), "link"))
    return spans


def _masked(text: str, spans: tuple[Protected, ...]) -> str:
    output: list[str] = []
    cursor = 0
    for item in spans:
        start, end = item.span.start, item.span.end
        value = text[start:end]
        hidden = sub(r"[^\r\n]", " ", value) if "\n" in value or "\r" in value else " " * len(value)
        output.extend((text[cursor:start], hidden))
        cursor = end
    return "".join((*output, text[cursor:]))


def parse_document(text: str, requested: InputFormat, terms: list[str]) -> Document:
    try:
        fmt = resolve_format(text, requested)
        offsets = _lines(text)
        lines = [text[start:end] for start, end in pairwise(offsets)]
        opaque = _opaque_source(lines, offsets, fmt)
        structure: tuple[str, ...] = ()
        paragraphs = {0}
        if fmt == "markdown":
            markdown_spans, structure, starts = _markdown_spans(text, offsets, opaque)
            opaque.extend(markdown_spans)
            paragraphs.update(starts)
        paragraphs.update(
            offsets[i + 1] for i, line in enumerate(lines) if not line.removeprefix(BOM).strip()
        )
        if any(
            item.span == Range(0, len(text)) and item.reasons == ("ambiguous_markdown",)
            for item in opaque
        ):
            return Document(
                text,
                fmt,
                digest(text),
                tuple(opaque),
                group_by_reason(opaque),
                _masked(text, tuple(opaque)),
                structure,
                (0, len(text)),
            )
        raw_spans = [
            *opaque,
            *_line_spans(lines, offsets, fmt),
            *lexical_spans(text, terms),
            *html_spans(text),
            *pattern_spans(text, CONTROL, "unicode_control"),
        ]
        protected = merge(raw_spans)
        return Document(
            text=text,
            format=fmt,
            sha256=digest(text),
            protected=protected,
            groups=group_by_reason(raw_spans),
            view=_masked(text, protected),
            structure=structure,
            paragraph_starts=tuple(sorted(paragraphs | {len(text)})),
        )
    except TimeoutError:
        raise regex_limit_error() from None
