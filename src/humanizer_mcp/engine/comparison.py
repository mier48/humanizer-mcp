from collections import Counter
from difflib import SequenceMatcher

import regex

from ..contracts import DiffChunk, Finding, Span

DIFF_TOKEN = regex.compile(r"\w+|\s+|[^\w\s]")
MAX_DIFF_TOKENS = 1600
MAX_DIFF_CHUNKS = 120
MAX_EXCERPT = 240


def _span(start: int, end: int) -> Span:
    return Span(start=start, end=end)


def _small_diff(original: str, candidate: str) -> list[DiffChunk] | None:
    old = list(DIFF_TOKEN.finditer(original))
    new = list(DIFF_TOKEN.finditer(candidate))
    if len(old) + len(new) > MAX_DIFF_TOKENS:
        return None
    matcher = SequenceMatcher(
        a=[item[0] for item in old], b=[item[0] for item in new], autojunk=True
    )
    offsets_a = [item.start() for item in old] + [len(original)]
    offsets_b = [item.start() for item in new] + [len(candidate)]
    chunks = []
    for op, a, b, c, d in matcher.get_opcodes():
        if op == "equal":
            continue
        chunks.append(
            DiffChunk(
                op=op,
                original_span=_span(offsets_a[a], offsets_a[b]),
                candidate_span=_span(offsets_b[c], offsets_b[d]),
                original_excerpt=original[
                    offsets_a[a] : min(offsets_a[b], offsets_a[a] + MAX_EXCERPT)
                ],
                candidate_excerpt=candidate[
                    offsets_b[c] : min(offsets_b[d], offsets_b[c] + MAX_EXCERPT)
                ],
            )
        )
    return chunks


def diff_text(original: str, candidate: str) -> tuple[list[DiffChunk], bool]:
    if original == candidate:
        return [], False
    limit = min(len(original), len(candidate))
    start = 0
    while start < limit and original[start] == candidate[start]:
        start += 1
    common_end = 0
    while common_end < limit - start and original[-1 - common_end] == candidate[-1 - common_end]:
        common_end += 1
    end_a, end_b = len(original) - common_end, len(candidate) - common_end
    middle_a, middle_b = original[start:end_a], candidate[start:end_b]
    chunks = _small_diff(middle_a, middle_b)
    if chunks is None:
        return [
            DiffChunk(
                op="insert" if not middle_a else "delete" if not middle_b else "replace",
                original_span=_span(start, end_a),
                candidate_span=_span(start, end_b),
                original_excerpt=middle_a[:MAX_EXCERPT],
                candidate_excerpt=middle_b[:MAX_EXCERPT],
            )
        ], True
    for item in chunks:
        for span in (item.original_span, item.candidate_span):
            span.start += start
            span.end += start
    truncated = len(chunks) > MAX_DIFF_CHUNKS or any(
        item.original_span.end - item.original_span.start > MAX_EXCERPT
        or item.candidate_span.end - item.candidate_span.start > MAX_EXCERPT
        for item in chunks
    )
    return chunks[:MAX_DIFF_CHUNKS], truncated


def unmatched(left: list[Finding], right: list[Finding]) -> list[Finding]:
    def key(item: Finding) -> tuple[str, str]:
        return item.rule_id, item.excerpt.casefold()

    remaining = Counter(key(item) for item in right)
    result = []
    for item in left:
        token = key(item)
        if remaining[token]:
            remaining[token] -= 1
        else:
            result.append(item)
    return result
