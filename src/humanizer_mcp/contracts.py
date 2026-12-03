from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from . import RULESET_VERSION, SCHEMA_VERSION, __version__

Language = Literal["auto", "es-ES", "en-US", "en-GB"]
ResolvedLanguage = Literal["es-ES", "en-US", "en-GB", "es", "en", "und", "mixed"]
Family = Literal["es", "en"]
InputFormat = Literal["plain", "markdown", "auto"]
Format = Literal["plain", "markdown"]
ProfileName = Literal[
    "neutral",
    "technical",
    "business",
    "email",
    "blog",
    "conversational",
    "academic",
    "marketing",
    "legal",
]
Intensity = Literal["conservative", "balanced", "strong"]
LengthMode = Literal["preserve", "concise", "expand"]
Mode = Literal["local", "provider"]
Category = Literal[
    "verbosity",
    "redundancy",
    "vagueness",
    "inflation",
    "nominalization",
    "rhythm",
    "parallelism",
    "cohesion",
    "lexicon",
    "format",
    "punctuation",
    "voice",
]
Severity = Literal["info", "minor", "major"]
Certainty = Literal["low", "medium", "high"]
CheckState = Literal["pass", "fail", "warning", "not_checked"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Envelope(Contract):
    schema_version: Literal["1.0"] = SCHEMA_VERSION


class Constraints(Contract):
    preserve_facts: bool = True
    preserve_quotes: bool = True
    preserve_numbers: bool = True
    preserve_structure: bool = True


SourceText = Annotated[
    str, Field(description="Non-empty Unicode document, up to 60,000 codepoints and 256 KiB UTF-8.")
]
ProtectedTerms = Annotated[
    list[str], Field(description="Up to 100 literal terms, 128 codepoints per term.")
]


class ReadabilityOptions(Contract):
    text: SourceText
    language: Language = "auto"
    format: InputFormat = "auto"


class TextOptions(ReadabilityOptions):
    profile: ProfileName = "neutral"
    intensity: Intensity = "conservative"
    length_mode: LengthMode = "preserve"
    protected_terms: ProtectedTerms = Field(default_factory=list)
    constraints: Constraints = Field(default_factory=Constraints)


class HumanizeOptions(TextOptions):
    mode: Mode = "local"


class PairOptions(Contract):
    original: SourceText
    candidate: SourceText
    language: Language = "auto"
    format: InputFormat = "auto"
    profile: ProfileName = "neutral"
    length_mode: LengthMode = "preserve"
    protected_terms: ProtectedTerms = Field(default_factory=list)
    constraints: Constraints = Field(default_factory=Constraints)


class RuleQuery(Contract):
    language: Language
    category: Category | None = None
    cursor: str | None = None
    limit: int = 50


class Span(Contract):
    start: int
    end: int
    unit: Literal["unicode_codepoint"] = "unicode_codepoint"


class Finding(Contract):
    id: str
    rule_id: str
    category: Category
    severity: Severity
    certainty: Certainty
    span: Span
    excerpt: str
    message: str
    suggestion: str
    auto_fixable: bool


class LanguageResolution(Contract):
    requested: Language
    resolved: ResolvedLanguage
    confidence: None = None


class LengthDistribution(Contract):
    short: int
    medium: int
    long: int
    very_long: int


class Repetition(Contract):
    ngram: str
    count: int


class Metrics(Contract):
    words: int
    sentences: int
    paragraphs: int
    average_sentence_words: float | None
    sentence_lengths: LengthDistribution
    repeated_trigrams: list[Repetition]
    connectors: dict[str, int]
    findings_per_100_words: float | None = None
    lexical_diversity_ttr: float | None
    emphasis_groups: int
    punctuation: dict[str, int]
    estimated_syllables: int | None = None
    flesch_reading_ease: float | None = None
    flesch_kincaid_grade_level: float | None = None
    fernandez_huerta: float | None = None
    readability_reason: (
        Literal[
            "too_few_words", "language_unresolved", "no_editable_content", "syllables_unavailable"
        ]
        | None
    ) = None


AnalysisStatus = Literal["ok", "no_editable_content", "partial"]


class ReadabilityResult(Envelope):
    language: LanguageResolution
    format: Format
    metrics: Metrics
    status: AnalysisStatus
    warnings: list[str] = Field(default_factory=list)


class Analysis(ReadabilityResult):
    engine_version: str = __version__
    ruleset_version: str = RULESET_VERSION
    source_sha256: str
    profile: ProfileName
    findings: list[Finding]
    protected_span_count: int
    total_findings: int
    returned_findings: int
    truncated: bool


class Patch(Contract):
    start: int
    end: int
    original: str
    replacement: str
    rule_id: str


class Issue(Contract):
    code: str
    message: str


class Validation(Envelope):
    status: Literal["ok", "validation_failed"]
    error_code: Literal["VALIDATION_FAILED"] | None = None
    protected_spans: CheckState
    numbers: CheckState
    links: CheckState
    quotes: CheckState
    structure: CheckState
    length: CheckState
    semantic_review: CheckState
    issues: list[Issue]
    warnings: list[str]


RewriteStatus = Literal["ok", "no_changes", "no_editable_content", "validation_failed"]


class Rewrite(Envelope):
    text: str
    mode: Mode
    status: RewriteStatus
    source_sha256: str
    patches: list[Patch]
    validation: Validation
    remaining_findings: list[Finding]
    analysis_truncated: bool
    before: Metrics
    after: Metrics
    warnings: list[str]


class EditableSegment(Contract):
    segment_id: str
    span: Span
    sha256: str
    text: str
    language: ResolvedLanguage


class ProtectedRange(Contract):
    span: Span
    reasons: list[str]


class EditorPolicy(Contract):
    profile: ProfileName
    intensity: Intensity
    length_mode: LengthMode
    formality: str
    address: str
    guidance: list[str]
    constraints: Constraints


class RewritePlan(Envelope):
    source_sha256: str
    language: LanguageResolution
    format: Format
    policy: EditorPolicy
    status: AnalysisStatus
    instructions: list[str]
    editable_segments: list[EditableSegment]
    protected_ranges: list[ProtectedRange]
    findings: list[Finding]
    total_findings: int
    truncated: bool
    warnings: list[str]


class DiffChunk(Contract):
    op: Literal["replace", "insert", "delete"]
    original_span: Span
    candidate_span: Span
    original_excerpt: str
    candidate_excerpt: str


class Comparison(Envelope):
    status: Literal["ok", "validation_failed"]
    validation: Validation
    before: Metrics
    after: Metrics
    diff: list[DiffChunk]
    diff_truncated: bool
    characters_delta: int
    words_delta: int
    added_findings: list[Finding]
    resolved_findings: list[Finding]
    findings_truncated: bool


class Profile(Contract):
    id: ProfileName
    version: str
    active_categories: list[Category]
    max_intensity: Intensity
    formality: str
    address: str
    preferred_length: LengthMode
    long_sentence_words: int
    guidance: list[str]


class ProfileList(Envelope):
    profiles: list[Profile]


class RuleExample(Contract):
    input: str
    expected: Literal["review", "no_match", "protected", "patch"]


class Matcher(Contract):
    type: Literal["literal_phrase", "builtin"]
    value: str
    case_sensitive: bool = False


class Rule(Contract):
    id: str
    language: Literal["common", "es-ES", "en", "en-GB", "en-US"]
    category: Category
    matcher: Matcher
    scope: Literal["sentence", "paragraph", "document"]
    severity: Severity
    default_certainty: Certainty
    fix_strategy: Literal["report_only", "suggest_only", "safe_patch", "contextual_rewrite"]
    minimum_intensity: Intensity = "conservative"
    profiles_disabled: list[ProfileName] = Field(default_factory=list)
    message: str
    suggestion: str
    source: str
    version: str
    examples: list[RuleExample]


class RulePage(Envelope):
    ruleset_version: str = RULESET_VERSION
    rules: list[Rule]
    total: int
    next_cursor: str | None


class Capabilities(Envelope):
    engine_version: str = __version__
    ruleset_version: str = RULESET_VERSION
    languages: list[Language]
    formats: list[InputFormat]
    transports: list[Literal["stdio", "streamable_http"]]
    rewrite_modes: list[Literal["local", "client", "provider"]]
    provider: Literal["openai"] | None
    max_chars: int
    max_bytes: int
    max_findings: int
    max_segments: int
    sampling_required: Literal[False] = False
