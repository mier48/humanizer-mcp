from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

import regex

from ..errors import EditorialError, ErrorCode

PATTERN_TIMEOUT = 0.20
LINE_END = regex.compile(r"\r\n|[\r\n]")

# Fixed, bounded patterns operate on source text. User terms enter only via regex.escape.
NUMBERS = regex.compile(
    r"(?<![\p{L}\p{M}\d])(?:(?:[<>≤≥]=?|[≈±])[ \t]{0,3})?"
    r"(?:(?:USD|EUR|GBP|[€£$])[ \t]{0,3})?[+\-−]?\d+"
    r"(?:[.,:/\-]\d+)*"
    r"(?:[ \u00a0\u202f]\d{3}(?!\d)(?:[.,]\d+)?)*"
    r"(?:[eE][+\-]?\d+)?"
    r"(?:[ \u00a0\u202f]{0,2}(?:°[CF]|[%‰€£$]|"
    r"(?:Gbps|Mbps|kWh|kW|GHz|MHz|GiB|MiB|KiB|GB|MB|KB|kg|mg|µg|µm|μg|μm|m²|m³|cm²|cm³|ml|km|cm|mm|ms|mL|"
    r"min|h|s|m|g|Hz|EUR|USD|GBP)(?![\p{L}\p{M}])))?"
)
ES_MONTH = r"(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)"
EN_MONTH = (
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
)
DATE = regex.compile(
    rf"\b(?:\d{{1,2}}(?:st|nd|rd|th)?[ \t]+(?:de[ \t]+)?(?:{ES_MONTH}|{EN_MONTH})"
    rf"(?:[ \t]+(?:de[ \t]+)?\d{{4}})?|{EN_MONTH}[ \t]+"
    r"\d{1,2}(?:st|nd|rd|th)?(?:,?[ \t]+\d{4})?)\b",
    regex.IGNORECASE,
)
WRITTEN_QUANTITY = regex.compile(
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"una?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|veinte|cien)"
    r"[ \u00a0\u202f]+(?:millones?|thousands?|percent|por[ \t]+ciento|"
    r"horas?|hours?|minutos?|minutes?|días?|days?|semanas?|weeks?|mes(?:es)?|months?|"
    r"años?|years?|veces|times?|metros?|met(?:er|re)s?|litros?|lit(?:er|re)s?|"
    r"kilogramos?|kilograms?|euros?|pounds?|dollars?)\b",
    regex.IGNORECASE,
)
OPAQUE_TOKEN = regex.compile(r"(?<![\w-])(?=[A-Za-z0-9_-]{0,255}\d)[A-Za-z0-9_-]{32,}(?![\w-])")
SECRET = regex.compile(
    r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY(?: BLOCK)?-----"
    r"(?s:.*?)"
    r"(?:-----END [A-Z ]{0,30}PRIVATE KEY(?: BLOCK)?-----|\Z)"
    r"|\b(?:sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{12,500}|"
    r"gh[pousr]_[A-Za-z0-9_]{12,255}|github_pat_[A-Za-z0-9_]{12,255}|"
    r"(?:AKIA|ASIA)[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{10,255}|"
    r"eyJ[A-Za-z0-9_-]{6,512}\.[A-Za-z0-9_-]{6,2048}\.[A-Za-z0-9_-]{6,1024})"
    r"|(?>\b(?i:bearer|basic)[ \t]+)[A-Za-z0-9_.~+/=-]{8,2048}"
    r"|\b(?i:[A-Za-z_][A-Za-z0-9_-]{0,48}_(?:KEY|TOKEN|PASSWORD|SECRET)|"
    r"api[ _-]?key|access[ _-]?token|client[ _-]?secret|secret|password|passwd|contraseña|authorization|token)"
    r"\b[\"']?[ \t]{0,12}[:=][ \t]{0,12}"
    r"(?:\"[^\"\r\n]{1,2048}\"|'[^'\r\n]{1,2048}'|[^\s,;}\]]{1,2048})"
)
LINK = regex.compile(
    r"<(?:(?:[A-Za-z][A-Za-z0-9+.-]{1,31}:[^\s<>]{1,2048})|"
    r"(?:[\w.+-]{1,128}@[\w.-]{1,253}\.[A-Za-z]{2,63}))>"
    r"|(?<![\w@])(?:[A-Za-z][A-Za-z0-9+.-]{1,20}://|www\.)"
    r"[^\s<>\x00-\x20«»“”\"']{1,4096}"
    r"|(?<![@\w])[\w.+-]{1,128}@[\w.-]{1,253}\.[A-Za-z]{2,63}\b"
)
TECHNICAL = regex.compile(
    r"(?<![\p{L}\p{M}\d_])(?:"
    r"(?:[A-Za-z]:[\\/]|(?:\.\.?|~)?/)[\w.@~%-][\w.@~%/\\:+-]{0,1023}"
    r"|[A-Za-z][\w.-]{0,127}/[\w.@~-][\w.@~%/\\:+-]{0,1023}"
    r"|(?:[a-z][A-Za-z0-9]*[A-Z]|[A-Z][a-z]+[A-Z])[A-Za-z0-9]*"
    r"|[A-Z]{2,}[A-Za-z0-9]*|[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+"
    r"|v\d+(?:\.\d+){1,6}(?:[-+][\w.-]{1,80})?"
    r"|[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}"
    r"|[a-fA-F0-9]{7,128}(?=[\p{P}\s]|\Z)"
    r"|--[A-Za-z][\w-]*"
    r")(?![\p{L}\p{M}\d_])"
)
QUOTES = regex.compile(
    r"«[^»]*»|“[^”]*”|„[^“]*“|‘(?:[^’]|(?<=\p{L})’(?=\p{L}))*’"
    r'|(?<!\\)"(?:[^"\\]|\\[^\r\n])*"'
    r"|(?<![\p{L}\p{M}\d\\])'(?:[^'\\\r\n]|\\[^\r\n])*'(?![\p{L}\p{M}\d])"
)
PLACEHOLDER = regex.compile(
    r"\{\{[^\r\n{}]{1,512}\}\}|\$\{[^\r\n{}]{1,512}\}|"
    r"\{[A-Za-z_][\w.-]{0,128}(?::[^{}\r\n]{1,64})?\}|"
    r"%%[A-Za-z_][\w.-]{0,128}%%|%\([A-Za-z_]\w{0,127}\)[a-zA-Z]|"
    r"%[sdif]\b|</?[A-Z][A-Z0-9_]{1,64}>|⟦[^⟦⟧\r\n]{1,256}⟧"
)
FORMULA = regex.compile(
    r"(?<![\\\w$])\$(?![\s$\d])[^$\r\n]{1,1024}\$"
    r"|\\\([^\r\n]{1,1024}?\\\)|\\\[[^\r\n]{1,1024}?\\\]"
    r"|(?<!\w)[A-Za-z][A-Za-z_0-9]{0,28}[ \t]{0,3}"
    r"(?:=|≠|[<>≤≥]=?)[ \t]{0,3}(?:[A-Za-z_][\w]*|[+\-]?\d[.,\d]*)"
)
COMMAND_LINE = regex.compile(
    r"^[ \t]*(?:(?:[$>#%][ \t]+)?(?:git|uv|npm|pnpm|pip|python(?:3)?|docker|kubectl|"
    r"curl|sudo|ssh|chmod|make|grep|rg|cat|ls|cd|export|apt|brew|bash|rm|rsync)"
    r"[ \t]+\S|(?:[$>%][ \t]+)\S|[A-Z_]{2,}=[^\s])"
)
INLINE_COMMAND = regex.compile(
    r"(?<![\w-])(?:git[ \t]+(?:add|checkout|clone|commit|diff|fetch|log|pull|push|rebase|reset|status|switch)"
    r"|uv[ \t]+(?:add|lock|pip|run|sync|tool)|docker[ \t]+(?:build|compose|exec|pull|ps|run)|"
    r"kubectl[ \t]+(?:apply|describe|get|logs)|python(?:3)?[ \t]+-m[ \t]+[\w.-]+)"
    r"(?:[ \t]+(?:--[\w-]+(?:=[\w./-]+)?|(?:\.{0,2}/)[\w./-]+)){0,6}(?![\w-])"
)
HTML_TAG = regex.compile(r"</?[A-Za-z][A-Za-z\d-]{0,127}(?:[ \t][^<>\r\n]{0,1024})?/?>|<!--")
HTML_ELEMENT = regex.compile(
    r"<(?P<closing>/)?(?P<name>[A-Za-z][A-Za-z\d-]{0,127})(?=[ \t/>])"
    r"(?P<attributes>[^<>\r\n]{0,1024})>",
)
VOID_HTML = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
CITATION = regex.compile(
    r"\[(?:\^?[\w.-]{1,128}|[\d,; –-]{1,36})\]|"
    r"\((?=[^()\r\n]{0,110}\b(?:19|20)\d{2}\b)[A-ZÀ-ÖØ-Þ][^()\r\n]{1,120}\)|"
    r"\b(?:doi:\s*)?10\.\d{4,9}/[^\s<>\[\]{}]{1,256}",
    regex.VERSION1,
)
BACKTICKS = regex.compile(r"(?<!\\)`+")
MD_LINK = regex.compile(
    r"!?\[(?:[^\[\]\r\n]|\[[^\[\]\r\n]{0,256}\]){0,512}\]"
    r"(?:\((?:[^()\r\n]|\([^()\r\n]{0,1024}\)){0,2048}\)|\[[^\[\]\r\n]{0,256}\])?"
)
MD_EMPHASIS = regex.compile(
    r"(?<![\w\\])(?P<mark>\*{1,2}|_{1,2}|~~)(?![\s*_~])"
    r"[^*_~\r\n]{1,1024}?(?<!\s)(?P=mark)(?![*_~])"
)
MD_ESCAPE = regex.compile(
    r"\\[!\"#$%&'()*+,\-./:;<=>?@\[\]\\^_`{|}~]|&(?:#x?[0-9A-Fa-f]+|\w{2,32});"
)
MD_PREFIX = regex.compile(r"^(?: {0,3}(?:[-+*]|\d{1,9}[.)])(?:[ \t]+(?:\[[ xX]\][ \t]+)?)|[ \t]+)")
MD_HINT = regex.compile(
    r"(?m)^(?:\ufeff)? {0,3}(?:[>#][ \t#]|[+*-][ \t]|\d{1,9}[.)][ \t]|"
    r"[`~]{3}|---[ \t]*\r?$|[|].+[|][ \t]*\r?$)"
    r"|(?:\[[^\]\r\n]{0,256}\][(\[]|`[^`\r\n]+`|\*\*[^*\r\n]+\*\*|<!--|</?[A-Za-z]+[ >/])"
)


@dataclass(frozen=True, slots=True, order=True)
class Range:
    start: int
    end: int

    def overlaps(self, other: Range) -> bool:
        return self.start < other.end and other.start < self.end


@dataclass(frozen=True, slots=True)
class Protected:
    span: Range
    reasons: tuple[str, ...]


def protect(start: int, end: int, reason: str) -> Protected:
    return Protected(Range(start, end), (reason,))


def merge(spans: Iterable[Protected]) -> tuple[Protected, ...]:
    merged: list[Protected] = []
    for item in sorted(spans, key=lambda protected: protected.span):
        if item.span.start == item.span.end:
            continue
        if merged and merged[-1].span.overlaps(item.span):
            previous = merged[-1]
            merged[-1] = Protected(
                Range(previous.span.start, max(previous.span.end, item.span.end)),
                tuple(sorted(set(previous.reasons) | set(item.reasons))),
            )
        else:
            merged.append(item)
    return tuple(merged)


def pattern_spans(
    text: str, pattern: regex.Pattern[str], reason: str, offset: int = 0
) -> list[Protected]:
    return [
        protect(offset + match.start(), offset + match.end(), reason)
        for match in pattern.finditer(text, timeout=PATTERN_TIMEOUT)
    ]


def html_spans(text: str) -> list[Protected]:
    openings: dict[str, list[int]] = defaultdict(list)
    spans: list[Protected] = []
    for tag in HTML_ELEMENT.finditer(text, timeout=PATTERN_TIMEOUT):
        name = tag["name"].lower()
        if name in VOID_HTML:
            continue
        if tag["closing"]:
            if openings[name]:
                spans.append(protect(openings[name].pop(), tag.end(), "html"))
        elif not tag["attributes"].endswith("/"):
            openings[name].append(tag.start())
    return spans


def lexical_spans(text: str, terms: list[str]) -> list[Protected]:
    patterns = [
        (SECRET, "secret"),
        (OPAQUE_TOKEN, "secret"),
        (LINK, "link"),
        (QUOTES, "quote"),
        (PLACEHOLDER, "placeholder"),
        (FORMULA, "formula"),
        (CITATION, "citation"),
        (TECHNICAL, "identifier"),
        (INLINE_COMMAND, "command"),
        (DATE, "date"),
        (WRITTEN_QUANTITY, "written_quantity"),
        (NUMBERS, "number"),
    ]
    spans = [item for pattern, reason in patterns for item in pattern_spans(text, pattern, reason)]
    if terms:
        # Longest first covers shorter matches at the same offset. Overlap scanning
        # still finds terms beginning inside an earlier longer term.
        variants = sorted(set(terms), key=lambda term: (-len(term), term))
        pattern = regex.compile("|".join(map(regex.escape, variants)))
        spans.extend(
            protect(match.start(), match.end(), "protected_term")
            for match in pattern.finditer(text, overlapped=True, timeout=PATTERN_TIMEOUT)
        )
    return spans


def code_spans(line: str, offset: int = 0) -> list[Protected]:
    runs = list(BACKTICKS.finditer(line, timeout=PATTERN_TIMEOUT))
    closing: dict[int, int] = {}
    next_run: dict[int, int] = {}
    for index in range(len(runs) - 1, -1, -1):
        length = len(runs[index][0])
        if length in next_run:
            closing[index] = next_run[length]
        next_run[length] = index

    result: list[Protected] = []
    index = 0
    while index < len(runs):
        end_index = closing.get(index)
        if end_index is None:
            index += 1
            continue
        result.append(protect(offset + runs[index].start(), offset + runs[end_index].end(), "code"))
        index = end_index + 1
    return result


def group_by_reason(spans: Iterable[Protected]) -> dict[str, list[Range]]:
    groups: dict[str, list[Range]] = defaultdict(list)
    for entry in spans:
        for reason in entry.reasons:
            groups[reason].append(entry.span)
    return dict(groups)


def regex_limit_error() -> EditorialError:
    return EditorialError(
        ErrorCode.LIMIT_EXCEEDED, "The document exceeded the text scanning budget."
    )
