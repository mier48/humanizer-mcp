from bisect import bisect_right

from ..contracts import Patch
from ..errors import EditorialError, ErrorCode
from .document import Document, digest
from .protection import Range


def select_patches(patches: list[Patch]) -> list[Patch]:
    selections: list[Patch] = []
    end = 0
    for patch in sorted(patches, key=lambda value: (value.start, value.end, value.rule_id)):
        if patch.start >= end:
            selections.append(patch)
            end = patch.end
    return selections


def apply_patches(document: Document, patches: list[Patch], expected_sha256: str) -> str:
    if document.sha256 != expected_sha256 or digest(document.text) != expected_sha256:
        raise EditorialError(ErrorCode.VALIDATION_FAILED, "The patch source has changed.")
    ends = [item.span.end for item in document.protected]
    result: list[str] = []
    cursor = 0
    for patch in patches:
        if (
            not cursor <= patch.start < patch.end <= len(document.text)
            or document.text[patch.start : patch.end] != patch.original
        ):
            raise EditorialError(
                ErrorCode.VALIDATION_FAILED, "Patch offsets or source are invalid."
            )
        index = bisect_right(ends, patch.start)
        if index < len(ends) and document.protected[index].span.overlaps(
            Range(patch.start, patch.end)
        ):
            raise EditorialError(ErrorCode.VALIDATION_FAILED, "A patch overlaps a protected range.")
        result.extend((document.text[cursor : patch.start], patch.replacement))
        cursor = patch.end
    return "".join((*result, document.text[cursor:]))
