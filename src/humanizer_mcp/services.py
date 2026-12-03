from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import TypeVar, get_args

import anyio
import regex
from pydantic import ValidationError

from .config import MAX_TERM_CHARS, MAX_TERMS, Settings
from .contracts import (
    Analysis,
    AnalysisStatus,
    Capabilities,
    Comparison,
    Constraints,
    EditableSegment,
    HumanizeOptions,
    Issue,
    Language,
    Metrics,
    PairOptions,
    Patch,
    Profile,
    ProfileList,
    ProtectedRange,
    ReadabilityOptions,
    ReadabilityResult,
    Rewrite,
    RewritePlan,
    RewriteStatus,
    RulePage,
    RuleQuery,
    Span,
    TextOptions,
    Validation,
)
from .engine.comparison import diff_text, unmatched
from .engine.document import Document, parse_document
from .engine.language import Languages, resolve_language
from .engine.metrics import metrics_for
from .engine.patches import apply_patches, select_patches
from .engine.rewrite_plan import editor_policy, instructions_for, segments_for
from .engine.rules import Findings, find_rules, get_profile, get_profiles, load_rules, page_rules
from .engine.segmentation import Prose, build_prose
from .engine.validation import validate
from .errors import EditorialError, ErrorCode
from .providers.base import ProviderRequest, ProviderResult, ProviderSegment, RewriteProvider

UNSUPPORTED_CONTROLS = regex.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class AnalysisContext:
    document: Document
    prose: Prose
    language: Languages
    status: AnalysisStatus
    warnings: list[str]


class EditorialService:
    def __init__(
        self, settings: Settings | None = None, provider: RewriteProvider | None = None
    ) -> None:
        self.settings = settings if settings is not None else Settings.model_construct()
        load_rules()
        get_profiles()
        self._provider = provider
        self._workers = anyio.CapacityLimiter(self.settings.max_concurrent_requests)
        self._provider_slots = anyio.CapacityLimiter(self.settings.max_provider_concurrency)

    async def run_cpu(self, work: Callable[[], T]) -> T:
        return await anyio.to_thread.run_sync(work, limiter=self._workers)

    def _check_text(self, text: str) -> None:
        if len(text) > self.settings.max_chars:
            raise EditorialError(
                ErrorCode.LIMIT_EXCEEDED,
                f"Use at most {self.settings.max_chars} Unicode codepoints.",
            )
        try:
            size = len(text.encode("utf-8"))
        except UnicodeEncodeError:
            raise EditorialError(
                ErrorCode.INVALID_ARGUMENT, "The text is not valid Unicode."
            ) from None
        if size > self.settings.max_bytes:
            raise EditorialError(
                ErrorCode.LIMIT_EXCEEDED, f"Use at most {self.settings.max_bytes} UTF-8 bytes."
            )
        if not text.removeprefix("\ufeff").strip() or UNSUPPORTED_CONTROLS.search(text):
            raise EditorialError(
                ErrorCode.INVALID_ARGUMENT, "Provide text without unsupported control characters."
            )

    def _check_constraints(self, constraints: Constraints, protected_terms: list[str]) -> None:
        if not all(constraints.model_dump().values()):
            raise EditorialError(
                ErrorCode.INVALID_ARGUMENT, "All integrity constraints are mandatory."
            )
        if len(protected_terms) > MAX_TERMS or any(
            len(term) > MAX_TERM_CHARS for term in protected_terms
        ):
            raise EditorialError(
                ErrorCode.LIMIT_EXCEEDED, "Protected terms must respect the count and size limits."
            )
        for term in protected_terms:
            if not term.strip() or UNSUPPORTED_CONTROLS.search(term):
                raise EditorialError(
                    ErrorCode.INVALID_ARGUMENT, "Protected terms must contain valid visible text."
                )
            try:
                term.encode("utf-8")
            except UnicodeEncodeError:
                raise EditorialError(
                    ErrorCode.INVALID_ARGUMENT, "Protected terms must be valid Unicode."
                ) from None

    def _context(
        self,
        options: ReadabilityOptions,
        terms: list[str],
    ) -> AnalysisContext:
        self._check_text(options.text)
        document = parse_document(options.text, options.format, terms)
        prose = build_prose(document)
        languages = resolve_language(options.language, prose)
        status: AnalysisStatus = "ok"
        warnings: list[str] = []
        if not prose.words:
            status = "no_editable_content"
        elif languages.resolution.resolved == "und":
            status = "partial"
            warnings.append("LANGUAGE_UNRESOLVED")
        elif languages.resolution.resolved == "mixed":
            status = "partial"
            warnings.append("MIXED_LANGUAGE")
        return AnalysisContext(document, prose, languages, status, warnings)

    def _analysis(
        self, context: AnalysisContext, options: TextOptions, profile: Profile
    ) -> tuple[Analysis, list[Patch]]:
        found: Findings = find_rules(
            context.document,
            context.prose,
            context.language,
            profile,
            options.intensity,
            self.settings.max_findings,
        )
        truncated = found.total > len(found.values)
        warnings = (
            [*context.warnings, "FINDINGS_TRUNCATED"] if truncated else list(context.warnings)
        )
        analysis = Analysis(
            source_sha256=context.document.sha256,
            language=context.language.resolution,
            format=context.document.format,
            profile=profile.id,
            metrics=self._metrics(context, found.total),
            findings=found.values,
            protected_span_count=len(context.document.protected),
            total_findings=found.total,
            returned_findings=len(found.values),
            truncated=truncated,
            warnings=warnings,
            status="partial" if truncated else context.status,
        )
        return analysis, found.patches

    def _metrics(self, context: AnalysisContext, total: int | None = None) -> Metrics:
        return metrics_for(
            context.document, context.prose, context.language.resolution.resolved, total
        )

    def _prepare(
        self,
        options: TextOptions,
    ) -> tuple[AnalysisContext, Profile, Analysis, list[Patch]]:
        self._check_constraints(options.constraints, options.protected_terms)
        context = self._context(options, options.protected_terms)
        profile = get_profile(options.profile)
        analysis, patches = self._analysis(context, options, profile)
        return context, profile, analysis, patches

    def analyze_text(self, options: TextOptions) -> Analysis:
        return self._prepare(options)[2]

    def compute_readability(self, options: ReadabilityOptions) -> ReadabilityResult:
        context = self._context(options, [])
        return ReadabilityResult(
            language=context.language.resolution,
            format=context.document.format,
            metrics=self._metrics(context),
            status=context.status,
            warnings=context.warnings,
        )

    def build_rewrite_plan(self, options: TextOptions) -> RewritePlan:
        context, profile, analysis, _ = self._prepare(options)
        segments, segment_truncated = segments_for(
            context.document,
            context.language.resolution,
            self.settings.max_segments,
        )
        protected_limit = 4 * self.settings.max_segments
        ranges_truncated = len(context.document.protected) > protected_limit
        warnings = list(analysis.warnings)
        if segment_truncated:
            warnings.append("EDITABLE_SEGMENTS_TRUNCATED")
        if ranges_truncated:
            warnings.append("PROTECTED_RANGES_TRUNCATED")
        return RewritePlan(
            source_sha256=context.document.sha256,
            language=context.language.resolution,
            format=context.document.format,
            policy=editor_policy(options, profile),
            status="partial" if segment_truncated or ranges_truncated else analysis.status,
            instructions=instructions_for(context.language.resolution),
            editable_segments=segments,
            protected_ranges=[
                ProtectedRange(
                    span=Span(start=item.span.start, end=item.span.end), reasons=list(item.reasons)
                )
                for item in context.document.protected[:protected_limit]
            ],
            findings=analysis.findings,
            total_findings=analysis.total_findings,
            truncated=analysis.truncated or segment_truncated or ranges_truncated,
            warnings=warnings,
        )

    def _pair(self, options: PairOptions) -> tuple[AnalysisContext, AnalysisContext]:
        self._check_constraints(options.constraints, options.protected_terms)
        before = self._context(
            ReadabilityOptions(
                text=options.original, language=options.language, format=options.format
            ),
            options.protected_terms,
        )
        after = self._context(
            ReadabilityOptions(
                text=options.candidate, language=options.language, format=before.document.format
            ),
            options.protected_terms,
        )
        return before, after

    def validate_rewrite(self, options: PairOptions) -> Validation:
        before, after = self._pair(options)
        return validate(
            before.document, after.document, before.prose, after.prose, options.length_mode
        )

    def compare_texts(self, options: PairOptions) -> Comparison:
        before, after = self._pair(options)
        validation = validate(
            before.document, after.document, before.prose, after.prose, options.length_mode
        )
        profile = get_profile(options.profile)
        editorial = TextOptions(text=options.original, profile=options.profile)
        first, _ = self._analysis(before, editorial, profile)
        second, _ = self._analysis(after, editorial, profile)
        chunks, truncated = diff_text(options.original, options.candidate)
        return Comparison(
            status=validation.status,
            validation=validation,
            before=first.metrics,
            after=second.metrics,
            diff=chunks,
            diff_truncated=truncated,
            characters_delta=len(options.candidate) - len(options.original),
            words_delta=second.metrics.words - first.metrics.words,
            added_findings=unmatched(second.findings, first.findings),
            resolved_findings=unmatched(first.findings, second.findings),
            findings_truncated=first.truncated or second.truncated,
        )

    def _finish(
        self,
        options: HumanizeOptions,
        context: AnalysisContext,
        profile: Profile,
        analysis: Analysis,
        patches: list[Patch],
    ) -> Rewrite:
        original = context.document
        candidate = (
            apply_patches(original, patches, analysis.source_sha256) if patches else original.text
        )
        after_context = context
        after = analysis
        if candidate != original.text:
            try:
                after_context = self._context(
                    ReadabilityOptions(
                        text=candidate, language=options.language, format=original.format
                    ),
                    options.protected_terms,
                )
            except EditorialError:
                return self._rejected(analysis, options, original.text)
        validation = validate(
            original,
            after_context.document,
            context.prose,
            after_context.prose,
            options.length_mode,
        )
        if validation.status == "validation_failed":
            return self._rejected(analysis, options, original.text, validation)
        if candidate != original.text:
            after, _ = self._analysis(after_context, options, profile)
        status: RewriteStatus = (
            "no_editable_content"
            if analysis.status == "no_editable_content"
            else "no_changes"
            if candidate == original.text
            else "ok"
        )
        return Rewrite(
            text=candidate,
            status=status,
            mode=options.mode,
            source_sha256=analysis.source_sha256,
            patches=patches,
            validation=validation,
            remaining_findings=after.findings,
            analysis_truncated=after.truncated,
            before=analysis.metrics,
            after=after.metrics,
            warnings=list(
                dict.fromkeys([*analysis.warnings, *after.warnings, *validation.warnings])
            ),
        )

    def _rejected(
        self,
        analysis: Analysis,
        options: HumanizeOptions,
        text: str,
        validation: Validation | None = None,
    ) -> Rewrite:
        if validation is None:
            validation = Validation(
                status="validation_failed",
                error_code="VALIDATION_FAILED",
                protected_spans="not_checked",
                numbers="not_checked",
                links="not_checked",
                quotes="not_checked",
                structure="not_checked",
                length="not_checked",
                semantic_review="not_checked",
                issues=[
                    Issue(
                        code="CANDIDATE_INVALID", message="The candidate violates document limits."
                    )
                ],
                warnings=[],
            )
        return Rewrite(
            text=text,
            status="validation_failed",
            mode=options.mode,
            source_sha256=analysis.source_sha256,
            patches=[],
            validation=validation,
            remaining_findings=analysis.findings,
            analysis_truncated=analysis.truncated,
            before=analysis.metrics,
            after=analysis.metrics,
            warnings=list(dict.fromkeys([*analysis.warnings, *validation.warnings])),
        )

    def humanize_local(self, options: HumanizeOptions) -> Rewrite:
        if options.mode != "local":
            raise EditorialError(ErrorCode.INVALID_ARGUMENT, "Use humanize_text for provider mode.")
        context, profile, analysis, proposed = self._prepare(options)
        return self._finish(options, context, profile, analysis, select_patches(proposed))

    def _provider_request(
        self,
        options: HumanizeOptions,
        context: AnalysisContext,
        profile: Profile,
    ) -> tuple[ProviderRequest, list[EditableSegment]]:
        segments, truncated = segments_for(
            context.document,
            context.language.resolution,
            self.settings.max_segments,
        )
        if truncated:
            raise EditorialError(
                ErrorCode.LIMIT_EXCEEDED, "Too many editable segments for one provider request."
            )
        request = ProviderRequest(
            policy=editor_policy(options, profile),
            segments=[
                ProviderSegment(segment_id=item.segment_id, text=item.text, language=item.language)
                for item in segments
            ],
        )
        if len(request.model_dump_json().encode("utf-8")) > self.settings.provider_max_input_bytes:
            raise EditorialError(
                ErrorCode.LIMIT_EXCEEDED, "The provider input exceeds its byte budget."
            )
        return request, segments

    def _provider_patches(
        self,
        result: ProviderResult,
        segments: list[EditableSegment],
    ) -> list[Patch]:
        try:
            parsed = ProviderResult.model_validate(result.model_dump())
        except (AttributeError, ValidationError):
            raise EditorialError(
                ErrorCode.PROVIDER_ERROR, "The provider returned an invalid response."
            ) from None
        replacements = parsed.replacements
        if len(replacements) != len(segments) or [item.segment_id for item in replacements] != [
            item.segment_id for item in segments
        ]:
            raise EditorialError(
                ErrorCode.PROVIDER_ERROR, "The provider changed segment identifiers or their order."
            )
        result_chars = sum(len(item.replacement) for item in replacements)
        if result_chars > self.settings.max_chars:
            raise EditorialError(
                ErrorCode.PROVIDER_ERROR, "The provider output exceeds its character budget."
            )
        patches = []
        for segment, edit in zip(segments, replacements, strict=True):
            replacement = edit.replacement
            if replacement == segment.text:
                continue
            if (
                len(replacement) > max(160, len(segment.text) * 2 + 64)
                or any(char in replacement for char in "\r\n")
                or replacement != replacement.strip()
                or UNSUPPORTED_CONTROLS.search(replacement)
            ):
                raise EditorialError(
                    ErrorCode.PROVIDER_ERROR,
                    "The provider returned an invalid segment replacement.",
                )
            patches.append(
                Patch(
                    start=segment.span.start,
                    end=segment.span.end,
                    original=segment.text,
                    replacement=replacement,
                    rule_id="provider.rewrite",
                )
            )
        return patches

    async def humanize_text(self, options: HumanizeOptions) -> Rewrite:
        if options.mode == "local":
            return await self.run_cpu(partial(self.humanize_local, options))
        if self._provider is None or not self.settings.allow_external_rewrite:
            raise EditorialError(
                ErrorCode.PROVIDER_UNAVAILABLE, "Provider mode is disabled or not configured."
            )
        context, profile, analysis, _ = await self.run_cpu(partial(self._prepare, options))
        request, segments = await self.run_cpu(
            partial(self._provider_request, options, context, profile)
        )
        if not segments:
            return await self.run_cpu(
                partial(self._finish, options, context, profile, analysis, [])
            )
        try:
            self._provider_slots.acquire_nowait()
        except anyio.WouldBlock:
            raise EditorialError(ErrorCode.LIMIT_EXCEEDED, "All provider slots are busy.") from None
        try:
            with anyio.fail_after(self.settings.provider_timeout_seconds):
                result = await self._provider.rewrite(request)
        except TimeoutError:
            raise EditorialError(
                ErrorCode.PROVIDER_TIMEOUT, "The provider request timed out."
            ) from None
        except EditorialError:
            raise
        except Exception:
            raise EditorialError(ErrorCode.PROVIDER_ERROR, "The provider request failed.") from None
        finally:
            self._provider_slots.release()
        patches = await self.run_cpu(partial(self._provider_patches, result, segments))
        return await self.run_cpu(
            partial(self._finish, options, context, profile, analysis, patches)
        )

    def list_language_rules(self, query: RuleQuery) -> RulePage:
        return page_rules(query)

    def list_profiles(self) -> ProfileList:
        return ProfileList(profiles=get_profiles())

    def get_capabilities(self) -> Capabilities:
        enabled = self._provider is not None and self.settings.allow_external_rewrite
        return Capabilities(
            languages=list(get_args(Language)),
            formats=["auto", "plain", "markdown"],
            transports=["stdio", "streamable_http"],
            rewrite_modes=["local", "client", "provider"] if enabled else ["local", "client"],
            provider="openai" if enabled and self.settings.provider == "openai" else None,
            max_chars=self.settings.max_chars,
            max_bytes=self.settings.max_bytes,
            max_findings=self.settings.max_findings,
            max_segments=self.settings.max_segments,
        )


def configured_service(settings: Settings) -> EditorialService:
    if settings.provider == "openai" and settings.allow_external_rewrite:
        try:
            from .providers.openai import OpenAIProvider
        except ImportError:
            raise EditorialError(
                ErrorCode.PROVIDER_UNAVAILABLE, "Install the openai extra."
            ) from None
        return EditorialService(settings, OpenAIProvider(settings))
    return EditorialService(settings)
