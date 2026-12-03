import json
from hashlib import sha256

import pytest

from humanizer_mcp.config import Settings
from humanizer_mcp.contracts import (
    Constraints,
    PairOptions,
    Patch,
    ReadabilityOptions,
    RuleQuery,
    TextOptions,
)
from humanizer_mcp.engine.comparison import diff_text
from humanizer_mcp.engine.document import parse_document
from humanizer_mcp.engine.metrics import syllables_en, syllables_es
from humanizer_mcp.engine.patches import apply_patches, select_patches
from humanizer_mcp.engine.rules import load_rules
from humanizer_mcp.errors import EditorialError, ErrorCode
from humanizer_mcp.services import EditorialService


@pytest.mark.parametrize("record", load_rules(), ids=lambda record: record.definition.id)
def test_rule_examples_match_only_the_intended_case(service, record):
    rule = record.definition
    language = "en-GB" if rule.language in {"common", "en"} else rule.language
    for example in rule.examples:
        result = service.analyze_text(
            TextOptions(
                text=example.input,
                language=language,
                profile="blog",
                intensity="strong",
            )
        )
        hits = [finding for finding in result.findings if finding.rule_id == rule.id]
        assert bool(hits) == (example.expected in {"review", "patch"})
        assert all(example.input[hit.span.start : hit.span.end] == hit.excerpt for hit in hits)
        if example.expected == "patch":
            assert hits[0].auto_fixable


@pytest.mark.parametrize(
    ("text", "requested", "expected", "status"),
    [
        ("Sí.", "auto", "und", "partial"),
        ("The light in the cabin stays on while we test the battery.", "auto", "en", "ok"),
        ("El equipo abre la puerta cuando el registro está listo.", "auto", "es", "ok"),
        ("The air in the garden is cool even when the sun is out.", "en-US", "en-US", "ok"),
        (
            "La règle prévoit un traitement particulier lorsque l'équipe quitte le bureau.",
            "auto",
            "und",
            "partial",
        ),
        (
            "El lector abre la puerta y enciende la luz.\n\nThe valve keeps the tank cool until the pump stops.",
            "auto",
            "mixed",
            "partial",
        ),
        ("`git status`", "auto", "und", "no_editable_content"),
    ],
)
def test_language_abstains_and_keeps_explicit_variants(service, text, requested, expected, status):
    answer = service.analyze_text(TextOptions(text=text, language=requested))
    assert answer.language.confidence is None
    assert (answer.language.resolved, answer.status) == (expected, status)


def test_metrics_span_abbreviations_and_language_formulas(service):
    sentence = "Consulte al Sr. Ruiz, p. ej., si la distancia supera 8,25 km. "
    analysis = service.compute_readability(
        ReadabilityOptions(
            text=sentence * 8,
            language="es-ES",
        )
    )
    stats = analysis.metrics
    assert stats.sentences == 8
    assert stats.paragraphs == 1
    assert stats.flesch_reading_ease is None
    assert stats.estimated_syllables is not None
    expected = (
        206.84 - 1.02 * stats.words / stats.sentences - 60 * stats.estimated_syllables / stats.words
    )
    assert stats.fernandez_huerta == round(expected, 2)
    assert stats.repeated_trigrams
    england = service.compute_readability(
        ReadabilityOptions(
            text="The guard checks the badge, e.g. before the gate opens. " * 8,
            language="en-GB",
        )
    ).metrics
    assert england.sentences == 8
    assert england.flesch_reading_ease is not None
    assert england.flesch_kincaid_grade_level is not None
    assert england.fernandez_huerta is None
    assert (
        service.compute_readability(
            ReadabilityOptions(text="We are here.")
        ).metrics.readability_reason
        == "too_few_words"
    )


@pytest.mark.parametrize(
    ("word", "es", "expected"),
    [
        ("vergüenza", True, 3),
        ("quién", True, 1),
        ("país", True, 2),
        ("ahí", True, 2),
        ("guion", True, 1),
        ("buey", True, 1),
        ("robots", True, 2),
        ("sky", False, 1),
        ("people", False, 2),
        ("queue", False, 1),
        ("printed", False, 2),
        ("stand-alone", False, 3),
        ("you’re", False, 1),
        ("xrt", False, 0),
        ("crwth", True, 0),
    ],
)
def test_syllable_approximations(word, es, expected):
    assert (syllables_es if es else syllables_en)(word.replace("’", "'")) == expected


def test_profiles_and_pagination_can_be_reused(service):
    profile_ids = {item.id for item in service.list_profiles().profiles}
    assert profile_ids == {
        "neutral",
        "technical",
        "business",
        "email",
        "blog",
        "conversational",
        "academic",
        "marketing",
        "legal",
    }
    service.list_profiles().profiles[0].guidance.clear()
    assert service.list_profiles().profiles[0].guidance

    rules = []
    cursor = None
    while True:
        page = service.list_language_rules(RuleQuery(language="en-GB", limit=3, cursor=cursor))
        rules.extend(page.rules)
        cursor = page.next_cursor
        if not cursor:
            break
    assert len({item.id for item in rules}) == len(rules) == page.total
    assert {item.language for item in rules} == {"common", "en", "en-GB"}
    one = service.list_language_rules(RuleQuery(language="es-ES", category="verbosity", limit=1))
    with pytest.raises(EditorialError, match="INVALID_ARGUMENT"):
        service.list_language_rules(RuleQuery(language="en-US", cursor=one.next_cursor))
    with pytest.raises(EditorialError, match="INVALID_ARGUMENT"):
        service.list_language_rules(RuleQuery(language="es-ES", limit=101))

    text = "The organisation published the minutes after the meeting."
    options = dict(text=text, language="en-US", intensity="strong")
    assert not service.analyze_text(TextOptions(profile="technical", **options)).findings
    assert service.analyze_text(TextOptions(profile="blog", **options)).findings
    assert not service.analyze_text(
        TextOptions(profile="blog", **(options | {"language": "auto"}))
    ).findings


def test_patch_source_and_overlap_validation():
    source = "check the `file` now."
    document = parse_document(source, "markdown", [])
    p1 = Patch(start=0, end=5, original="check", replacement="inspect", rule_id="test")
    p2 = Patch(start=3, end=7, original="ck t", replacement="bad", rule_id="test")
    assert select_patches([p2, p1]) == [p1]
    result = apply_patches(document, [p1], document.sha256)
    assert result == "inspect the `file` now."
    inside = Patch(start=11, end=15, original="file", replacement="other", rule_id="test")
    for patches, digest in (
        ([p2, p1], document.sha256),
        ([p1], "0" * 64),
        ([inside], document.sha256),
        ([p1.model_copy(update={"original": "other"})], document.sha256),
    ):
        with pytest.raises(EditorialError, match="VALIDATION_FAILED"):
            apply_patches(document, patches, digest)


def test_plans_preserve_bom_and_unicode_boundaries(service):
    text = "\ufeff## Selección\r\n\r\n🙂 Es importante sen\u0303alar que el filtro lleva `código`. "
    result = service.build_rewrite_plan(TextOptions(text=text, language="es-ES"))
    assert text == "\ufeff" + text.removeprefix("\ufeff")
    assert result.source_sha256 == sha256(text.encode()).hexdigest()
    assert len(result.editable_segments) == 1
    segment = result.editable_segments[0]
    assert segment.text == text[segment.span.start : segment.span.end]
    assert segment.sha256 == sha256(segment.text.encode()).hexdigest()
    assert result.findings and "sen\u0303alar" in result.findings[0].excerpt
    assert all("código" not in segment.text for segment in result.editable_segments)
    assert {reason for item in result.protected_ranges for reason in item.reasons} >= {
        "heading",
        "unicode_control",
        "line_ending",
        "code",
    }


def test_truncated_findings_and_plan_ranges_warn():
    service = EditorialService(Settings.model_construct(max_findings=1, max_segments=1))
    text = "El guardia anota  el turno en la hoja. La pared deja  entrar luz por el patio.\n\nOtra parte cita `una llave`."
    plan = service.build_rewrite_plan(
        TextOptions(text=text, language="es-ES", length_mode="expand")
    )
    result = service.analyze_text(TextOptions(text=text, language="es-ES"))
    assert len(plan.editable_segments) == 1
    assert plan.truncated and result.truncated
    assert result.total_findings == 2 and result.returned_findings == 1
    assert plan.status == "partial"
    assert "EDITABLE_SEGMENTS_TRUNCATED" in plan.warnings
    assert "FINDINGS_TRUNCATED" in plan.warnings


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"text": "\ufeff \t"}, ErrorCode.INVALID_ARGUMENT),
        ({"text": "hola\x00"}, ErrorCode.INVALID_ARGUMENT),
        ({"text": "\ud800"}, ErrorCode.INVALID_ARGUMENT),
        ({"text": "x" * 60_001}, ErrorCode.LIMIT_EXCEEDED),
        ({"text": "contenido", "protected_terms": ["x"] * 101}, ErrorCode.LIMIT_EXCEEDED),
        ({"text": "contenido", "protected_terms": ["x" * 129]}, ErrorCode.LIMIT_EXCEEDED),
        ({"text": "contenido", "protected_terms": [" "]}, ErrorCode.INVALID_ARGUMENT),
        ({"text": "contenido", "protected_terms": ["\ud800"]}, ErrorCode.INVALID_ARGUMENT),
        (
            {"text": "contenido", "constraints": Constraints(preserve_structure=False)},
            ErrorCode.INVALID_ARGUMENT,
        ),
    ],
)
def test_document_limit_errors(service, kwargs, code):
    with pytest.raises(EditorialError) as error:
        service.analyze_text(TextOptions(**kwargs))
    assert error.value.code == code


def test_utf8_limits_are_independent():
    tiny = EditorialService(Settings.model_construct(max_chars=20, max_bytes=8))
    with pytest.raises(EditorialError, match="UTF-8"):
        tiny.analyze_text(TextOptions(text="🙂🙂🙂"))


@pytest.mark.parametrize(
    ("old", "new", "check"),
    [
        ("It is not able to start.", "It is notable to start.", "semantic_review"),
        ("Take ≤ 4 mg in the morning.", "Take ≥ 4 mg in the morning.", "numbers"),
        ("Ana leyó 4 páginas y Luca leyó 8.", "Luca leyó 4 páginas y Ana leyó 8.", "numbers"),
        (
            "Edita [el mapa][x].\n\n[x]: https://example.org/a",
            "Edita [el mapa][x].\n\n[x]: https://example.org/b",
            "links",
        ),
        ("The bill includes {{local_fee}}.", "The bill includes {{other_fee}}.", "protected_spans"),
        (
            "## Keep this header\n\nThe main road is open.",
            "# Keep this header\n\nThe main road is open.",
            "structure",
        ),
        (
            "La cita es el 3 de diciembre de 2026.",
            "La cita es el 3 de noviembre de 2026.",
            "numbers",
        ),
        ("La prueba dura tres días.", "La prueba dura dos días.", "numbers"),
        ("The reserve holds 4 m³ of water.", "The reserve holds 4 m² of water.", "numbers"),
        (
            "El tablón dice «usa\r\nla entrada del sur».",
            "El tablón dice «usa\r\nla entrada del norte».",
            "quotes",
        ),
        (
            "Antes de apagar, ejecuta git status --short.",
            "Antes de apagar, ejecuta git diff --short.",
            "protected_spans",
        ),
    ],
)
def test_critical_changes_return_failed_validation(service, old, new, check):
    result = service.validate_rewrite(PairOptions(original=old, candidate=new))
    assert result.status == "validation_failed"
    assert result.error_code == "VALIDATION_FAILED"
    assert getattr(result, check) == "fail"


def test_compare_returns_diff_and_resolved_findings(service):
    original = "El equipo deja  una nota junto al mapa."
    candidate = "El equipo deja una nota junto al mapa."
    result = service.compare_texts(
        PairOptions(original=original, candidate=candidate, language="es-ES")
    )
    assert result.status == "ok" and result.characters_delta == -1
    assert len(result.diff) == 1
    assert result.diff[0].op == "delete"
    assert result.resolved_findings[0].rule_id.endswith("word_space.001")
    assert result.validation.semantic_review == "not_checked"
    result = service.compare_texts(
        PairOptions(original=candidate, candidate=original, language="es-ES")
    )
    assert result.added_findings


def test_bounded_diff_uses_source_offsets_when_coarse():
    old, new = "z " + "old " * 2000 + "end", "z " + "next " * 2000 + "end"
    chunks, truncated = diff_text(old, new)
    assert truncated and len(chunks) == 1
    assert chunks[0].original_span.start == 2
    assert old[chunks[0].original_span.end :] == " end"
    assert diff_text("identical", "identical") == ([], False)


def test_metrics_warn_for_mixed_or_unknown_long_text(service):
    original = " ".join(["mnlk jqprst pxl krn"] * 20)
    unknown = service.compute_readability(ReadabilityOptions(text=original))
    assert unknown.metrics.readability_reason == "language_unresolved"
    invalid_syllables = service.compute_readability(
        ReadabilityOptions(text=original, language="en-US")
    )
    assert invalid_syllables.metrics.readability_reason == "syllables_unavailable"


def test_capabilities_schema(service):
    data = json.loads(service.get_capabilities().model_dump_json())
    assert data["schema_version"] == "1.0"
    assert data["rewrite_modes"] == ["local", "client"]
    assert data["provider"] is None
