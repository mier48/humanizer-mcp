from base64 import b64decode, urlsafe_b64encode
from binascii import Error as BinaryError
from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from unicodedata import normalize

import regex
from pydantic import TypeAdapter

from .. import RULESET_VERSION
from ..contracts import (
    Finding,
    Intensity,
    Patch,
    Profile,
    ProfileName,
    Rule,
    RulePage,
    RuleQuery,
    Span,
)
from ..errors import EditorialError, ErrorCode
from .document import Document
from .language import EN, ES, INTENSITIES, Languages
from .protection import PATTERN_TIMEOUT, Range, regex_limit_error
from .segmentation import Prose

RULE_PACKAGE = files("humanizer_mcp")
RULE_FILES = ("common.json", "es-ES.json", "en-US.json", "en-GB.json")
NO_ECHO = ES | EN | {"had", "que", "sí", "very", "really", "so", "much", "thanks", "bye"}

PUNCTUATION = {
    "comma_space": regex.compile(r"(?<=[\p{L}\p{M}]) {1,4}(?=,[ \t]+\p{Ll})"),
    "word_space": regex.compile(r"(?<=\p{Ll}|\p{M}) {2,3}(?=\p{Ll})"),
    "repeated_comma": regex.compile(r"(?<=[\p{L}\p{M}]),{2,3}(?=[ \t]+\p{Ll})"),
}
PAIRS = {
    "es_parallel": (
        regex.compile(r"(?i)\bpor un lado\b"),
        regex.compile(r"(?i)\b(?:por otro(?: lado)?|de otro lado)\b"),
    ),
    "en_parallel": (
        regex.compile(r"(?i)\bon the one hand\b"),
        regex.compile(r"(?i)\bon the other(?: hand)?\b"),
    ),
}
REGISTER = {
    "es_address": (
        regex.compile(r"(?i)\b(?:tú|contigo|tuya|tuyo)\b"),
        regex.compile(r"(?i)\b(?:usted|ustedes)\b"),
    ),
    "en_address": (
        regex.compile(r"(?i)\b(?:hey folks|you guys|hey there)\b"),
        regex.compile(r"(?i)\b(?:we hereby|please be advised|please find attached)\b"),
    ),
}
STACKED = {
    "es_connectors": regex.compile(
        r"(?i)\b(?:sin embargo|no obstante|además|por tanto|en consecuencia),[ \t]+"
        r"(?:sin embargo|no obstante|además|por tanto|en consecuencia)(?=[,;])"
    ),
    "en_connectors": regex.compile(
        r"(?i)\b(?:however|nevertheless|moreover|furthermore|therefore),[ \t]+"
        r"(?:however|nevertheless|moreover|furthermore|therefore)(?=[,;])"
    ),
}
SPECIAL = frozenset({"echo", "long_sentence", "serial_openers", "emphasis_density"})


@dataclass(frozen=True, slots=True)
class CompiledRule:
    definition: Rule
    pattern: regex.Pattern[str] | None


@lru_cache(maxsize=1)
def _load_profiles() -> dict[ProfileName, Profile]:
    data = RULE_PACKAGE.joinpath("profiles", "builtin.json").read_bytes()
    profiles = TypeAdapter(list[Profile]).validate_json(data)
    if len(profiles) != 9 or len({profile.id for profile in profiles}) != len(profiles):
        raise RuntimeError("The bundled profiles are incomplete.")
    if any(
        not profile.active_categories or profile.long_sentence_words < 15 for profile in profiles
    ):
        raise RuntimeError("Invalid bundled editorial profile.")
    return {profile.id: profile for profile in profiles}


def get_profile(name: ProfileName) -> Profile:
    return _load_profiles()[name].model_copy(deep=True)


def get_profiles() -> list[Profile]:
    return [profile.model_copy(deep=True) for profile in _load_profiles().values()]


def _literal(rule: Rule) -> regex.Pattern[str]:
    parts = [
        "(?:"
        + "|".join(
            regex.escape(form)
            for form in dict.fromkeys((normalize("NFC", part), normalize("NFD", part)))
        )
        + ")"
        for part in rule.matcher.value.split()
    ]
    phrase = r"[ \t]+".join(parts)
    options = regex.VERSION1 if rule.matcher.case_sensitive else regex.VERSION1 | regex.IGNORECASE
    return regex.compile(rf"(?<![\p{{L}}\p{{M}}\d_]){phrase}(?![\p{{L}}\p{{M}}\d_])", options)


@lru_cache(maxsize=1)
def load_rules() -> tuple[CompiledRule, ...]:
    adapter = TypeAdapter(list[Rule])
    catalogue = [
        rule
        for path in RULE_FILES
        for rule in adapter.validate_json(RULE_PACKAGE.joinpath("rulepacks", path).read_bytes())
    ]
    if len({rule.id for rule in catalogue}) != len(catalogue):
        raise RuntimeError("Duplicate rule identifiers in bundled catalogue.")
    compiled: list[CompiledRule] = []
    for rule in sorted(catalogue, key=lambda rule: rule.id):
        if (
            rule.version != RULESET_VERSION
            or not any(example.expected in {"review", "patch"} for example in rule.examples)
            or not any(example.expected in {"no_match", "protected"} for example in rule.examples)
            or not rule.matcher.value.strip()
        ):
            raise RuntimeError("Invalid bundled editorial rule.")
        key = rule.matcher.value
        if rule.matcher.type == "literal_phrase":
            pattern: regex.Pattern[str] | None = _literal(rule)
        elif key in SPECIAL or key in PAIRS or key in REGISTER:
            pattern = None
        elif key in PUNCTUATION or key in STACKED:
            pattern = (PUNCTUATION | STACKED)[key]
        else:
            raise RuntimeError("Unknown builtin rule matcher.")
        if rule.fix_strategy == "safe_patch" and key not in {"comma_space", "word_space"}:
            raise RuntimeError("Only vetted matchers may apply automatic patches.")
        compiled.append(CompiledRule(rule, pattern))
    return tuple(compiled)


def page_rules(query: RuleQuery) -> RulePage:
    if query.limit < 1 or query.limit > 100:
        raise EditorialError(ErrorCode.INVALID_ARGUMENT, "Rule page size must be 1–100.")
    languages = {"common", query.language}
    if query.language in {"en-US", "en-GB"}:
        languages.add("en")
    rules = [
        item.definition
        for item in load_rules()
        if (query.language == "auto" or item.definition.language in languages)
        and (query.category is None or item.definition.category == query.category)
    ]
    prefix = f"{RULESET_VERSION}/{query.language}/{query.category or '*'}"
    start = 0
    if query.cursor is not None:
        try:
            if len(query.cursor) > 160:
                raise ValueError
            raw = b64decode(query.cursor.encode("ascii"), altchars=b"-_", validate=True).decode(
                "ascii"
            )
            key, offset = raw.rsplit("/", 1)
            start = int(offset)
            if key != prefix or str(start) != offset or not 1 <= start < len(rules):
                raise ValueError
        except (ValueError, UnicodeError, BinaryError):
            raise EditorialError(
                ErrorCode.INVALID_ARGUMENT, "Invalid cursor for this rule query."
            ) from None
    end = start + query.limit
    cursor = urlsafe_b64encode(f"{prefix}/{end}".encode()).decode() if end < len(rules) else None
    return RulePage(
        rules=[rule.model_copy(deep=True) for rule in rules[start:end]],
        total=len(rules),
        next_cursor=cursor,
    )


@dataclass(frozen=True, slots=True)
class Signal:
    span: Range
    replacement: str | None = None


@dataclass(frozen=True, slots=True)
class Findings:
    values: list[Finding]
    patches: list[Patch]
    total: int


def effective_intensity(requested: Intensity, profile: Profile) -> Intensity:
    return (
        profile.max_intensity
        if INTENSITIES[requested] > INTENSITIES[profile.max_intensity]
        else requested
    )


def _allowed_language(rule: Rule, language: Languages, index: int) -> bool:
    if rule.language == "common":
        return True
    family = language.sentence_families[index]
    if rule.language == "es-ES":
        return family == "es"
    if rule.language == "en":
        return family == "en"
    return family == "en" and rule.language == language.resolution.requested


def _word_signals(key: str, prose: Prose, profile: Profile, document: Document) -> Iterator[Signal]:
    if key == "long_sentence":
        for sentence in prose.sentences:
            if len(sentence.words) > profile.long_sentence_words:
                yield Signal(sentence.words[0].span)
    elif key == "echo":
        for sentence in prose.sentences:
            for left, right in zip(sentence.words, sentence.words[1:], strict=False):
                gap = document.text[left.span.end : right.span.start]
                if (
                    left.key == right.key
                    and len(left.key) >= 4
                    and left.key not in NO_ECHO
                    and gap
                    and all(char in " \t" for char in gap)
                ):
                    yield Signal(Range(left.span.start, right.span.end))
    elif key == "serial_openers":
        groups: dict[int, list[tuple[tuple[str, ...], Range]]] = defaultdict(list)
        for sentence in prose.sentences:
            if len(sentence.words) >= 3:
                opener = sentence.words[:2]
                groups[sentence.paragraph_index].append(
                    (
                        tuple(word.key for word in opener),
                        Range(opener[0].span.start, opener[1].span.end),
                    )
                )
        for group in groups.values():
            for first, second, third in zip(group, group[1:], group[2:], strict=False):
                if first[0] == second[0] == third[0]:
                    yield Signal(third[1])
    elif key == "emphasis_density":
        starts = sorted(span.start for span in document.groups.get("emphasis", []))
        for paragraph in prose.paragraphs:
            count = bisect_left(starts, paragraph.span.end) - bisect_left(
                starts, paragraph.span.start
            )
            if count >= 3:
                yield Signal(paragraph.words[0].span)


def _paragraph_signals(key: str, prose: Prose, document: Document) -> Iterator[Signal]:
    first, second = (PAIRS | REGISTER)[key]
    for part in prose.paragraphs:
        match = first.search(document.view, part.span.start, part.span.end)
        if match is None:
            continue
        counterpart = second.search(document.view, part.span.start, part.span.end)
        if (key in PAIRS and counterpart is None) or (key in REGISTER and counterpart is not None):
            yield Signal(Range(*match.span()))


def _signals(
    rule: CompiledRule,
    document: Document,
    prose: Prose,
    profile: Profile,
) -> Iterator[Signal]:
    key = rule.definition.matcher.value
    if rule.pattern is not None:
        replacement = {"word_space": " ", "comma_space": ""}.get(key)
        for match in rule.pattern.finditer(document.view, timeout=PATTERN_TIMEOUT):
            yield Signal(Range(*match.span()), replacement)
    elif key in SPECIAL:
        yield from _word_signals(key, prose, profile, document)
    else:
        yield from _paragraph_signals(key, prose, document)


def _safe_typography(document: Document, span: Range, prose: Prose, sentence: int) -> bool:
    part = prose.sentences[sentence]
    left = max(part.span.start, span.start - 128)
    right = min(part.span.end, span.end + 128)
    window = document.text[left:right]
    if (
        len(part.words) < 5
        or any(mark in window for mark in ("|", "\t", "\r", "\n"))
        or document.text[part.span.end - 1] not in ".?!…"
        or not all(char in " ," for char in document.text[span.start : span.end])
    ):
        return False
    return not any(
        character in document.text[span.start - 1 : span.start] for character in "`*/_=\\"
    )


def find_rules(
    document: Document,
    prose: Prose,
    language: Languages,
    profile: Profile,
    intensity: Intensity,
    limit: int,
) -> Findings:
    level = INTENSITIES[effective_intensity(intensity, profile)]
    active = set(profile.active_categories)
    sentence_starts = [sentence.span.start for sentence in prose.sentences]
    protected_ends = [item.span.end for item in document.protected]
    signals: list[tuple[Range, Rule, str | None]] = []
    try:
        for compiled in load_rules():
            rule = compiled.definition
            if (
                rule.category not in active
                or profile.id in rule.profiles_disabled
                or INTENSITIES[rule.minimum_intensity] > level
                or not sentence_starts
            ):
                continue
            for hit in _signals(compiled, document, prose, profile):
                span = hit.span
                sentence = bisect_right(sentence_starts, span.start) - 1
                if (
                    sentence < 0
                    or span.end > prose.sentences[sentence].span.end
                    or not _allowed_language(rule, language, sentence)
                ):
                    continue
                blocked = bisect_right(protected_ends, span.start)
                if blocked < len(document.protected) and document.protected[blocked].span.overlaps(
                    span
                ):
                    continue
                replacement = hit.replacement
                if replacement is not None and not _safe_typography(
                    document, span, prose, sentence
                ):
                    replacement = None
                signals.append((span, rule, replacement))
    except TimeoutError:
        raise regex_limit_error() from None

    ordered = sorted(signals, key=lambda hit: (hit[0].start, hit[1].id, hit[0].end))
    findings: list[Finding] = []
    patches: list[Patch] = []
    for number, (span, rule, replacement) in enumerate(ordered[:limit], 1):
        excerpt = document.text[span.start : span.end]
        findings.append(
            Finding(
                id=f"f_{number:04d}",
                rule_id=rule.id,
                category=rule.category,
                severity=rule.severity,
                certainty=rule.default_certainty,
                span=Span(start=span.start, end=span.end),
                excerpt=excerpt,
                message=rule.message,
                suggestion=rule.suggestion,
                auto_fixable=replacement is not None,
            )
        )
        if replacement is not None:
            patches.append(
                Patch(
                    start=span.start,
                    end=span.end,
                    original=excerpt,
                    replacement=replacement,
                    rule_id=rule.id,
                )
            )
    return Findings(findings, patches, len(ordered))
