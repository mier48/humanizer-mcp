from typing import Annotated, Protocol

from pydantic import Field

from ..contracts import Contract, EditorPolicy, ResolvedLanguage


class ProviderSegment(Contract):
    segment_id: str
    text: str
    language: ResolvedLanguage


class ProviderRequest(Contract):
    policy: EditorPolicy
    segments: list[ProviderSegment]


class SegmentReplacement(Contract):
    segment_id: str
    replacement: str


class ReplacementBatch(Contract):
    replacements: list[SegmentReplacement]


class ProviderResult(ReplacementBatch):
    input_tokens: Annotated[int | None, Field(ge=0)] = None
    output_tokens: Annotated[int | None, Field(ge=0)] = None


class RewriteProvider(Protocol):
    async def rewrite(self, request: ProviderRequest) -> ProviderResult: ...
