from hypothesis import given, settings
from hypothesis import strategies as st

from humanizer_mcp.contracts import HumanizeOptions, TextOptions
from humanizer_mcp.engine.document import parse_document
from humanizer_mcp.engine.patches import apply_patches


@settings(max_examples=80, deadline=None)
@given(
    before=st.text(alphabet="abxyzéñ.,!?  🙂\r\n\u0301#*[]", max_size=100),
    after=st.text(alphabet="abxyzéñ.,!?  🙂\r\n\u0301#*[]", max_size=100),
    fmt=st.sampled_from(("plain", "markdown", "auto")),
)
def test_document_partitions_offsets_and_patches_are_stable(service, before, after, fmt):
    protected = "proyecto-fijo"
    text = f"{before}\n\nLa empresa guarda  las notas de {protected} junto al mapa.\n\n{after}"
    options = HumanizeOptions(text=text, language="es-ES", format=fmt, protected_terms=[protected])
    doc = parse_document(text, fmt, [protected])
    assert len(doc.view) == len(text)
    assert text.count(protected) == 1
    assert all(
        left.span.end <= right.span.start
        for left, right in zip(doc.protected, doc.protected[1:], strict=False)
    )
    result = service.humanize_local(options)
    assert result == service.humanize_local(options)
    assert result.text.count(protected) == 1
    assert result.text == apply_patches(doc, result.patches, doc.sha256)
    result = service.analyze_text(TextOptions(text=text, language="es-ES", format=fmt))
    assert all(text[item.span.start : item.span.end] == item.excerpt for item in result.findings)
