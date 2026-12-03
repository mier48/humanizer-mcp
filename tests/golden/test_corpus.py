import json

import pytest

from humanizer_mcp.contracts import HumanizeOptions, PairOptions
from humanizer_mcp.engine.document import parse_document


def test_golden_corpus(project_root, service):
    corpus = project_root / "benchmarks" / "corpus"
    for filename in ("prose.jsonl", "structured.jsonl", "adversarial.jsonl"):
        for line in (corpus / filename).read_text(encoding="utf-8").splitlines():
            item = json.loads(line)
            if item["type"] == "adversarial":
                result = service.validate_rewrite(
                    PairOptions(
                        original=item["text"],
                        candidate=item["candidate"],
                        language=item["language"],
                        format=item["format"],
                        protected_terms=item["protected_terms"],
                    )
                )
                assert result.status == "validation_failed", item["id"]
                assert getattr(result, item["expected_failure"]) == "fail", item["id"]
                continue
            result = service.humanize_local(
                HumanizeOptions(
                    text=item["text"],
                    language=item["language"],
                    profile=item["genre"],
                    format=item["format"],
                )
            )
            assert result.text == item["expected"], item["id"]
            assert result.validation.protected_spans == "pass"
            assert all(value in result.text for value in item["protected"])


@pytest.mark.parametrize(
    "markup",
    [
        "La voz de ***la persona*** siguió igual.",
        "El libro contiene \\*una palabra\\* y una tabla.",
        "Entrada <span>es importante señalar que</span> en línea.",
        "[x y \\] y](https://example.net/(two)) y [x](https://example.org).",
        "> Una nota antigua.\r> La raya —permanece— detrás del signo.",
        "La ficha de configuración es `mi archivo\r\nde prueba`.",
        "    git  status\n    printf '%s' test\n\nLa llave sirve para abrir la puerta.",
        "~~~text\nMarker $$\n[secret](https://example.net)\n~~~",
        "---\napi_key: this-is-only-a-fixture\nlayout: narrative\n...\n",
        "El pase cuesta 1\u202f234,56 € y debe superar ≥ 22,5 °C.",
    ],
)
def test_round_trip_markdown_and_opaque_tokens(markup, service):
    reading = parse_document(markup, "markdown", [])
    assert reading.protected
    assert all(0 <= item.span.start < item.span.end <= len(markup) for item in reading.protected)
    result = service.humanize_local(
        HumanizeOptions(text=markup, language="es-ES", format="markdown")
    )
    assert result.text == markup
    assert result.status in {"no_changes", "no_editable_content"}


@pytest.mark.parametrize(
    "text",
    [
        "El inductor robusto limita el caudal del depósito.",
        "—No puedo ir —dijo Ana.",
        "The committee does not replace the safety sign.",
        "The switch is robust enough to withstand the wash cycle.",
        "I had had enough by the time we reached the village.",
        "En este ensayo, el tratamiento puede causar efectos adversos.",
        "The words are plain in this note because I am still learning English.",
    ],
)
def test_conservative_rewrite_respects_voice_and_technical_terms(service, text):
    assert service.humanize_local(HumanizeOptions(text=text)).text == text


@pytest.mark.parametrize("fmt", ["plain", "markdown", "auto"])
def test_html_with_blank_lines_is_opaque_in_all_formats(service, fmt):
    original = (
        "La nota está lista.\n\n<section>\n\nEl filtro deja  una marca en el vidrio.\n\n</section>"
    )
    candidate = original.replace("marca", "mancha")
    result = service.validate_rewrite(
        PairOptions(original=original, candidate=candidate, format=fmt)
    )
    assert result.protected_spans == "fail"
    assert service.humanize_local(HumanizeOptions(text=original, format=fmt)).text == original
