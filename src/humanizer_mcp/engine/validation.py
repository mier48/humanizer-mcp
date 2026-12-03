from bisect import bisect_left
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

import regex

from ..contracts import CheckState, Issue, LengthMode, Validation
from .document import Document, digest
from .language import EN, ES
from .protection import LINE_END, Range
from .segmentation import Prose, Word

AUX = frozenset(
    [
        "accept",
        "add",
        "allow",
        "areas",
        "based",
        "datos",
        "dic",
        "document",
        "each",
        "en",
        "even",
        "first",
        "guide",
        "group",
        "have",
        "holds",
        "item",
        "last",
        "line",
        "lines",
        "move",
        "next",
        "note",
        "notes",
        "now",
        "other",
        "part",
        "plan",
        "reads",
        "remain",
        "review",
        "says",
        "served",
        "staff",
        "still",
        "take",
        "takes",
        "team",
        "tells",
        "thing",
        "time",
        "use",
        "uses",
        "using",
        "well",
        "used",
        "while",
        "yes",
        "dijo",
        "vale",
        "valor",
        "vemos",
        "quiere",
        "cambio",
        "graba",
        "esto",
        "deja",
        "dados",
        "añade",
        "añade",
        "si",
        "escenario",
        "sigue",
        "siguen",
        "vuelve",
        "queda",
        "quedaron",
        "tiene",
    ]
)
STOP = EN | ES | AUX
MARKERS: dict[str, regex.Pattern[str]] = {
    "negation": regex.compile(
        r"\b(?:no(?! (?:obstante|solo|sólo|solamente|necesariamente)\b)|"
        r"not(?! (?:only|just|merely|necessarily)\b)|never|none|cannot|"
        r"neither|nothing|nunca|jamás|nadie|ningún|ninguna|ninguno|"
        r"without|sin(?! (?:embargo|duda)\b)|\w+n['’]t)\b"
    ),
    "possibility": regex.compile(
        r"\b(?:may|might|could|possibly|perhaps|pued[ea](?:n)?|podr(?:á|ían?|emos|án)|quizá[sz]?)\b"
    ),
    "permission": regex.compile(
        r"\b(?:can|permitted|allowed|permitid[oa]s?|autoriza(?:d[ao]s?)?)\b"
    ),
    "obligation": regex.compile(
        r"\b(?:must|required|mandatory|shall|debe(?:n|rá|rán|ría|rían)?|"
        r"obligatori[oa]s?|exig(?:e|en|ido))\b"
    ),
    "recommendation": regex.compile(r"\b(?:should|recomend(?:able|ad[oa]s?)|conviene)\b"),
    "condition": regex.compile(
        r"\b(?:if|provided that|as long as|only when|unless|siempre que|siempre y cuando|"
        r"a menos que|salvo que|únicamente si|en caso de|si)\b"
    ),
    "cause": regex.compile(r"\b(?:because|due to|since|porque|debido a|puesto que|a causa de)\b"),
    "consequence": regex.compile(
        r"\b(?:as a result|therefore|thus|consequently|por tanto|por lo tanto|en consecuencia|por eso)\b"
    ),
    "exclusion": regex.compile(r"\b(?:except|excepto|salvo(?! que\b)|excluding|excluyendo)\b"),
    "comparison": regex.compile(
        r"\b(?:at least|at most|at minimum|at maximum|more than|less than|"
        r"al menos|como mínimo|como máximo|más de|menos de|a lo sumo)\b"
    ),
    "quantity": regex.compile(
        r"\b(?:half|double|twice|todas?|todos?|every|all|both|only|"
        r"mitad|doble|amb[oa]s|único|única|solo(?! (?:se|hay)\\b))\b"
    ),
}
FIRM_MARKERS = frozenset(
    {
        "negation",
        "condition",
        "obligation",
        "exclusion",
        "comparison",
        "possibility",
        "permission",
    }
)


def _hashes(document: Document, ranges: Iterable[Range]) -> tuple[str, ...]:
    return tuple(digest(document.text[span.start : span.end]) for span in sorted(set(ranges)))


def _group(document: Document, *groups: str) -> tuple[str, ...]:
    return _hashes(document, (span for group in groups for span in document.groups.get(group, ())))


def _protected(document: Document) -> tuple[tuple[tuple[str, ...], str], ...]:
    return tuple(
        (item.reasons, digest(document.text[item.span.start : item.span.end]))
        for item in document.protected
    )


def _important(word: Word) -> bool:
    return len(word.key) > 2 and word.key not in STOP


def _capitalized(word: Word) -> bool:
    return word.text[0].isupper() and _important(word)


@dataclass(frozen=True, slots=True)
class NumberContext:
    neighbors: frozenset[str]
    named: frozenset[str]


def _number_contexts(document: Document, prose: Prose) -> list[NumberContext]:
    numbers = sorted(set(document.groups.get("number", [])))
    positions = [word.span.start for word in prose.words]
    sentence_ends = [sentence.span.end for sentence in prose.sentences]
    contexts: list[NumberContext] = []
    previous_end = 0
    for index, span in enumerate(numbers):
        sentence_index = bisect_left(sentence_ends, span.start + 1)
        sentence = (
            prose.sentences[sentence_index] if sentence_index < len(prose.sentences) else None
        )
        lower = max(previous_end, span.start - 72, sentence.span.start if sentence else 0)
        upper = min(
            numbers[index + 1].start if index + 1 < len(numbers) else len(document.text),
            span.end + 36,
            sentence.span.end if sentence else len(document.text),
        )
        previous_end = span.end
        left = [
            word
            for word in prose.words[
                bisect_left(positions, lower) : bisect_left(positions, span.start)
            ]
            if _important(word)
        ][-4:]
        right = [
            word
            for word in prose.words[
                bisect_left(positions, span.end) : bisect_left(positions, upper)
            ]
            if _important(word)
        ][:2]
        relevant = left or right
        contexts.append(
            NumberContext(
                neighbors=frozenset(word.key for word in relevant),
                named=frozenset(word.key for word in left if _capitalized(word)),
            )
        )
    return contexts


def _compare_numbers(before: Document, after: Document, first: Prose, second: Prose) -> CheckState:
    if _group(before, "number", "date", "written_quantity") != _group(
        after, "number", "date", "written_quantity"
    ):
        return "fail"
    old = _number_contexts(before, first)
    new = _number_contexts(after, second)
    old_terms: Counter[str] = Counter(term for context in old for term in context.neighbors)
    new_terms: Counter[str] = Counter(term for context in new for term in context.neighbors)
    result: CheckState = "pass"
    for left, right in zip(old, new, strict=True):
        if left.named and right.named and left.named.isdisjoint(right.named):
            return "fail"
        exchanged = (left.neighbors - right.neighbors) & new_terms.keys()
        incoming = (right.neighbors - left.neighbors) & old_terms.keys()
        if exchanged and incoming:
            return "fail"
        if left.neighbors and right.neighbors and left.neighbors.isdisjoint(right.neighbors):
            result = "warning"
    return result


@dataclass(frozen=True, slots=True)
class FactSignals:
    markers: dict[str, tuple[frozenset[str], ...]]
    names: frozenset[str]
    sentences: tuple[tuple[str, ...], ...]
    vocabulary: frozenset[str]


def _fact_signals(prose: Prose) -> FactSignals:
    markers: dict[str, list[frozenset[str]]] = {kind: [] for kind in MARKERS}
    names: set[str] = set()
    sentences = []
    vocabulary: set[str] = set()
    for sentence in prose.sentences:
        sequence = tuple(word.key for word in sentence.words)
        sentences.append(sequence)
        vocabulary.update(sequence)
        names.update(word.key for word in sentence.words[1:] if _capitalized(word))
        searchable = " ".join(sequence)
        # Repeated checks are on bounded input and static patterns. Occurrences retain
        # nearby content words so moving one marker between clauses can be detected.
        offsets: list[int] = []
        cursor = 0
        for word in sequence:
            offsets.append(cursor)
            cursor += len(word) + 1
        for kind, pattern in MARKERS.items():
            for match in pattern.finditer(searchable):
                start, end = bisect_left(offsets, match.start()), bisect_left(offsets, match.end())
                markers[kind].append(
                    frozenset(
                        word.key
                        for word in (
                            *sentence.words[max(0, start - 3) : start],
                            *sentence.words[end : end + 5],
                        )
                        if _important(word)
                    )
                )
    return FactSignals(
        {kind: tuple(contexts) for kind, contexts in markers.items()},
        frozenset(names),
        tuple(sentences),
        frozenset(vocabulary),
    )


def _added_claim(old: FactSignals, new: FactSignals) -> bool:
    if len(new.sentences) <= len(old.sentences):
        return False
    old_sentences = set(old.sentences)
    if not any(sentence in old_sentences for sentence in new.sentences):
        return False
    for sentence in new.sentences:
        content = {word for word in sentence if len(word) > 2 and word not in STOP}
        if (
            len(sentence) >= 3
            and sentence not in old_sentences
            and len(content) >= 2
            and len(content - old.vocabulary) >= max(2, len(content) * 0.65)
        ):
            return True
    return False


def _check_facts(first: Prose, second: Prose) -> tuple[CheckState, list[Issue]]:
    old, new = _fact_signals(first), _fact_signals(second)
    issues: list[Issue] = []
    warnings: list[Issue] = []
    for kind in MARKERS:
        previous, current = old.markers[kind], new.markers[kind]
        if len(previous) != len(current):
            issue = Issue(
                code=f"FACT_{kind.upper()}_CHANGED", message=f"Review the changed {kind} markers."
            )
            (issues if kind in FIRM_MARKERS else warnings).append(issue)
        elif previous != current:
            if (
                len(previous) == 1
                and previous[0]
                and current[0]
                and previous[0].isdisjoint(current[0])
                and (previous[0] & new.vocabulary)
                and (current[0] & old.vocabulary)
                and kind in FIRM_MARKERS
            ):
                issues.append(
                    Issue(
                        code=f"FACT_{kind.upper()}_MOVED",
                        message=f"A {kind} marker moved to another clause.",
                    )
                )
            elif any(
                left and right and left.isdisjoint(right)
                for left, right in zip(previous, current, strict=True)
            ):
                warnings.append(
                    Issue(
                        code=f"FACT_{kind.upper()}_CONTEXT",
                        message=f"The context of a {kind} marker changed.",
                    )
                )
    if new.names - old.names - old.vocabulary:
        issues.append(
            Issue(
                code="FACT_ENTITY_ADDED",
                message="The candidate introduces a possible named entity.",
            )
        )
    elif old.names - new.names - new.vocabulary:
        warnings.append(
            Issue(code="FACT_ENTITY_REMOVED", message="A possible named entity disappeared.")
        )
    if _added_claim(old, new):
        issues.append(
            Issue(
                code="FACT_CLAIM_ADDED",
                message="An added sentence contains unsupported new details.",
            )
        )
    return ("fail" if issues else "warning"), [*issues, *warnings]


def _length_check(before: int, after: int, mode: LengthMode) -> CheckState:
    if before < 25:
        return "not_checked"
    ratio = after / before
    acceptable = {"preserve": (0.75, 1.25), "concise": (0.50, 1.05), "expand": (0.90, 1.50)}
    minimum, maximum = acceptable[mode]
    return "pass" if minimum <= ratio <= maximum else "warning"


def _structure(document: Document) -> tuple[object, ...]:
    return (
        document.structure,
        tuple(match[0] for match in LINE_END.finditer(document.text)),
        tuple(not line.strip() for line in LINE_END.split(document.text)),
    )


def validate(
    before: Document, after: Document, first: Prose, second: Prose, mode: LengthMode
) -> Validation:
    protected: CheckState = "pass" if _protected(before) == _protected(after) else "fail"
    numbers = _compare_numbers(before, after, first, second)
    links: CheckState = "pass" if _group(before, "link") == _group(after, "link") else "fail"
    quotes: CheckState = (
        "pass"
        if _group(before, "quote", "block_quote", "citation")
        == _group(after, "quote", "block_quote", "citation")
        else "fail"
    )
    structure: CheckState = "pass" if _structure(before) == _structure(after) else "fail"
    length = _length_check(len(first.words), len(second.words), mode)
    whitespace_only = before.text == after.text or (
        len(first.words) == len(second.words)
        and regex.sub(r"\s+", "", before.text) == regex.sub(r"\s+", "", after.text)
        and all(
            left.key == right.key for left, right in zip(first.words, second.words, strict=True)
        )
    )
    semantic: CheckState = "not_checked"
    issues: list[Issue] = []
    if not whitespace_only:
        semantic, issues = _check_facts(first, second)
    checks = [
        (protected, "PROTECTED_SPANS_CHANGED", "The protected source ranges changed."),
        (
            numbers,
            "NUMBERS_CHANGED",
            "Numeric values, units or their association with nearby subjects changed.",
        ),
        (links, "LINKS_CHANGED", "A link or address changed."),
        (quotes, "QUOTES_CHANGED", "A quotation or reference changed."),
        (structure, "STRUCTURE_CHANGED", "Block, delimiter or line structure changed."),
    ]
    issues.extend(
        Issue(code=code, message=message) for state, code, message in checks if state == "fail"
    )
    if len(first.words) and not len(second.words):
        issues.append(
            Issue(code="PROSE_REMOVED", message="The candidate removes all editable prose.")
        )
        semantic = "fail"
    warnings = []
    if numbers == "warning":
        warnings.append("NUMERIC_CONTEXT_REVIEW")
    if length == "warning":
        warnings.append("LENGTH_OUTSIDE_PREFERENCE")
    if semantic == "warning":
        warnings.append("SEMANTIC_REVIEW_REQUIRED")
    failed = semantic == "fail" or any(state == "fail" for state, _, _ in checks)
    return Validation(
        status="validation_failed" if failed else "ok",
        error_code="VALIDATION_FAILED" if failed else None,
        protected_spans=protected,
        numbers=numbers,
        links=links,
        quotes=quotes,
        structure=structure,
        length=length,
        semantic_review=semantic,
        issues=issues,
        warnings=warnings,
    )
