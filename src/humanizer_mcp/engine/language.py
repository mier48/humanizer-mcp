from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import regex

from ..contracts import Family, Language, LanguageResolution, ResolvedLanguage
from .segmentation import Prose, Word, words

ES = frozenset(
    [
        "a",
        "al",
        "algo",
        "aquí",
        "cada",
        "como",
        "cómo",
        "con",
        "cuando",
        "cual",
        "de",
        "del",
        "desde",
        "donde",
        "durante",
        "e",
        "el",
        "ella",
        "ellos",
        "en",
        "entre",
        "era",
        "esa",
        "ese",
        "esta",
        "estas",
        "este",
        "esto",
        "fue",
        "ha",
        "hay",
        "la",
        "las",
        "le",
        "les",
        "lo",
        "los",
        "más",
        "mientras",
        "muy",
        "nada",
        "no",
        "nos",
        "o",
        "otra",
        "para",
        "pero",
        "por",
        "porque",
        "que",
        "qué",
        "se",
        "sea",
        "ser",
        "si",
        "sí",
        "sin",
        "sobre",
        "son",
        "su",
        "sus",
        "también",
        "te",
        "tiene",
        "todos",
        "tras",
        "tu",
        "tú",
        "un",
        "una",
        "unas",
        "uno",
        "usted",
        "ya",
        "y",
        "junto",
        "servicio",
        "permite",
        "puede",
        "deben",
        "pueden",
        "nueva",
        "está",
        "están",
    ]
)
EN = frozenset(
    [
        "a",
        "about",
        "after",
        "again",
        "all",
        "also",
        "am",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "both",
        "but",
        "by",
        "can",
        "could",
        "do",
        "does",
        "down",
        "each",
        "from",
        "had",
        "has",
        "have",
        "here",
        "how",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "may",
        "might",
        "more",
        "most",
        "must",
        "no",
        "not",
        "of",
        "on",
        "once",
        "only",
        "or",
        "our",
        "over",
        "should",
        "so",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "under",
        "until",
        "up",
        "use",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "will",
        "with",
        "without",
        "would",
        "you",
        "your",
        "service",
        "across",
        "enables",
        "allows",
        "needs",
        "leaves",
    ]
)
ES_ONLY = ES - EN
EN_ONLY = EN - ES
ACCENTED = regex.compile(r"[áéíóúüñ]")

OTHER_LANGUAGE_MARKERS = frozenset(
    {
        "avec",
        "chez",
        "dans",
        "des",
        "du",
        "lorsque",
        "même",
        "nous",
        "par",
        "pour",
        "prévoit",
        "vous",
        "être",
        "équipe",
        "auch",
        "das",
        "den",
        "der",
        "die",
        "eine",
        "für",
        "nicht",
        "und",
        "ainda",
        "através",
        "então",
        "não",
        "pela",
        "são",
        "você",
        "vocês",
        "mais",
        "anche",
        "della",
        "gli",
        "nelle",
        "nella",
        "quindi",
        "sono",
        "dopo",
    }
)

INTENSITIES = {"conservative": 0, "balanced": 1, "strong": 2}


def infer_family(tokens: Sequence[Word], *, minimum_words: int = 6) -> Family | None:
    if len(tokens) < minimum_words:
        return None
    frequencies = Counter(token.key for token in tokens)
    outside = sum(
        min(count, 3)
        for word, count in frequencies.items()
        if word in OTHER_LANGUAGE_MARKERS or word.startswith(("l'", "j'", "qu'"))
    )
    scores = {
        "es": sum(min(count, 3) for word, count in frequencies.items() if word in ES_ONLY)
        + sum(1 for word in frequencies.keys() - ES_ONLY if ACCENTED.search(word)),
        "en": sum(min(count, 3) for word, count in frequencies.items() if word in EN_ONLY),
    }
    spanish, english = scores["es"], scores["en"]
    threshold = max(3, len(frequencies) // 12)
    if outside >= 2 and max(spanish, english) <= outside * 2:
        return None
    if spanish >= threshold and spanish - english >= 2 and spanish >= english * 1.65:
        return "es"
    if english >= threshold and english - spanish >= 2 and english >= spanish * 1.65:
        return "en"
    return None


def family_of(language: ResolvedLanguage) -> Family | None:
    if language in {"es", "es-ES"}:
        return "es"
    if language in {"en", "en-US", "en-GB"}:
        return "en"
    return None


@dataclass(frozen=True, slots=True)
class Languages:
    resolution: LanguageResolution
    paragraph_families: tuple[Family | None, ...]
    sentence_families: tuple[Family | None, ...]


def resolve_language(requested: Language, prose: Prose) -> Languages:
    paragraph_families = tuple(infer_family(part.words) for part in prose.paragraphs)
    detected = tuple(infer_family(part.words) for part in prose.sentences)
    dominant = infer_family(prose.words)
    resolved: ResolvedLanguage
    if requested != "auto":
        resolved = requested
        dominant = family_of(requested)
    elif {"es", "en"} <= (set(paragraph_families) | set(detected)):
        resolved = "mixed"
    else:
        resolved = dominant or "und"

    paragraph_languages = tuple(
        family or (dominant if resolved != "mixed" else None) for family in paragraph_families
    )
    sentence_languages: tuple[Family | None, ...] = tuple(
        specific or paragraph_languages[part.paragraph_index]
        for part, specific in zip(prose.sentences, detected, strict=True)
    )
    if resolved in {"und", "mixed"} and not prose.paragraphs:
        resolved = "und"
    return Languages(
        LanguageResolution(requested=requested, resolved=resolved),
        paragraph_languages,
        sentence_languages,
    )


def segment_language(text: str, parent: LanguageResolution) -> ResolvedLanguage:
    family = infer_family(words(text))
    if family is None:
        return parent.resolved if parent.resolved != "mixed" else "und"
    return parent.resolved if family == family_of(parent.resolved) else family
