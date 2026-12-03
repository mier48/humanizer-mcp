from collections import Counter
from functools import lru_cache
from statistics import mean

import regex

from ..contracts import LengthDistribution, Metrics, Repetition, ResolvedLanguage
from .document import Document
from .language import family_of
from .segmentation import Prose

MIN_READABILITY_WORDS = 50
ES_VOWELS = frozenset("aeiouáéíóúü")
ES_STRONG = frozenset("aeoáéíóú")
ES_STRESSED_WEAK = frozenset("íú")
ES_ABBREVIATIONS = {"sr": 2, "sra": 3, "srta": 4, "p": 1, "ej": 3, "dr": 2, "dra": 3}
EN_GROUPS = regex.compile(r"[aeiouy]+")
EN_SYLLABLES = {
    "able": 2,
    "area": 3,
    "being": 2,
    "business": 2,
    "different": 3,
    "does": 1,
    "every": 2,
    "g": 1,
    "mr": 2,
    "mrs": 2,
    "ms": 1,
    "dr": 2,
    "hour": 1,
    "hours": 1,
    "idea": 3,
    "ideas": 3,
    "people": 2,
    "queue": 1,
    "queues": 1,
    "quiet": 2,
    "real": 1,
    "science": 2,
    "scientific": 4,
    "through": 1,
    "used": 1,
    "usually": 4,
    "very": 2,
    "water": 2,
    "while": 1,
    "world": 1,
}
CONNECTORS = {
    "es": [
        "además",
        "ahora bien",
        "así que",
        "aunque",
        "en cambio",
        "en consecuencia",
        "en primer lugar",
        "no obstante",
        "por ello",
        "por eso",
        "por tanto",
        "sin embargo",
    ],
    "en": [
        "although",
        "as a result",
        "besides",
        "consequently",
        "even so",
        "furthermore",
        "however",
        "in contrast",
        "in particular",
        "meanwhile",
        "moreover",
        "therefore",
    ],
}
ALL_CONNECTORS = frozenset(phrase for group in CONNECTORS.values() for phrase in group)


@lru_cache(maxsize=2048)
def syllables_es(word: str) -> int:
    if "-" in word or "‐" in word:
        return sum(syllables_es(part) for part in regex.split("[-‐]", word) if part)
    if word in ES_ABBREVIATIONS:
        return ES_ABBREVIATIONS[word]
    vowel_count = 0
    previous = ""
    for index, character in enumerate(word):
        after = word[index + 1 : index + 2]
        before = word[index - 1 : index] if index else ""
        if character == "u" and before in {"g", "q"} and after in {"e", "é", "i", "í"}:
            continue
        if character == "h" and previous and after in ES_VOWELS:
            continue
        if character == "y" and not after:
            character = "i"
        if character not in ES_VOWELS:
            previous = ""
            continue
        if (
            not previous
            or (character in ES_STRONG and previous in ES_STRONG)
            or (character == previous and character in "iuü")
            or (character in ES_STRESSED_WEAK or previous in ES_STRESSED_WEAK)
        ):
            vowel_count += 1
        previous = character
    return vowel_count


@lru_cache(maxsize=2048)
def syllables_en(word: str) -> int:
    if "-" in word or "‐" in word:
        return sum(syllables_en(part) for part in regex.split("[-‐]", word) if part)
    word = word.removesuffix("'s").replace("'", "")
    if word in EN_SYLLABLES:
        return EN_SYLLABLES[word]
    if not word.isascii() or not word.isalpha():
        return 0
    groups = len(EN_GROUPS.findall(word[1:] if word.startswith("y") else word))
    if (groups > 1 and word.endswith("e") and not regex.search(r"[^aeiouy]le$", word)) or (
        groups > 1
        and word.endswith(("ed", "es"))
        and not regex.search(r"(?:[td]ed|[sxz]es|[cs]hes|[cg]es|[aeiouy]es)$", word)
    ):
        groups -= 1
    return groups


def metrics_for(
    document: Document,
    prose: Prose,
    language: ResolvedLanguage,
    finding_count: int | None = None,
) -> Metrics:
    tokens = prose.words
    keys = [token.key for token in tokens]
    sentence_counts = [len(sentence.words) for sentence in prose.sentences]
    count = len(keys)
    family = family_of(language)
    wanted = frozenset(CONNECTORS[family]) if family else ALL_CONNECTORS
    connectors: Counter[str] = Counter()
    trigram_counts: Counter[tuple[str, str, str]] = Counter()
    for sentence in prose.sentences:
        sequence = [word.key for word in sentence.words]
        for index, key in enumerate(sequence):
            if key in wanted:
                connectors[key] += 1
            if index + 1 < len(sequence):
                bigram = f"{key} {sequence[index + 1]}"
                if bigram in wanted:
                    connectors[bigram] += 1
            if index + 2 < len(sequence):
                trigram = (key, sequence[index + 1], sequence[index + 2])
                trigram_counts[trigram] += 1
                phrase = " ".join(trigram)
                if phrase in wanted:
                    connectors[phrase] += 1

    repeated = sorted(
        ((trigram, n) for trigram, n in trigram_counts.items() if n > 1),
        key=lambda item: (-item[1], item[0]),
    )[:10]
    average = mean(sentence_counts) if sentence_counts else None
    result = Metrics(
        words=count,
        sentences=len(sentence_counts),
        paragraphs=len(prose.paragraphs),
        average_sentence_words=round(average, 2) if average is not None else None,
        sentence_lengths=LengthDistribution(
            short=sum(n <= 10 for n in sentence_counts),
            medium=sum(11 <= n <= 20 for n in sentence_counts),
            long=sum(21 <= n <= 35 for n in sentence_counts),
            very_long=sum(n > 35 for n in sentence_counts),
        ),
        repeated_trigrams=[Repetition(ngram=" ".join(trigram), count=n) for trigram, n in repeated],
        connectors=dict(sorted(connectors.items())),
        findings_per_100_words=round(100 * finding_count / count, 3)
        if count and finding_count is not None
        else None,
        lexical_diversity_ttr=round(len(set(keys)) / count, 4) if count else None,
        emphasis_groups=sum(
            signature.startswith(("inline:em_open", "inline:strong_open", "inline:s_open"))
            for signature in document.structure
        ),
        punctuation={
            mark: document.view.count(mark) for mark in ("—", ";", ":", "!", "?", "¡", "¿", "…")
        },
    )
    if not count:
        result.readability_reason = "no_editable_content"
    elif count < MIN_READABILITY_WORDS or average is None:
        result.readability_reason = "too_few_words"
    elif family is None:
        result.readability_reason = "language_unresolved"
    else:
        syllables = syllables_es if family == "es" else syllables_en
        counts = [syllables(key) for key in keys]
        if counts.count(0) > count * 0.05:
            result.readability_reason = "syllables_unavailable"
        else:
            result.estimated_syllables = sum(max(1, n) for n in counts)
            per_word = result.estimated_syllables / count
            if family == "es":
                result.fernandez_huerta = round(206.84 - 1.02 * average - 60 * per_word, 2)
            else:
                result.flesch_reading_ease = round(206.835 - 1.015 * average - 84.6 * per_word, 2)
                result.flesch_kincaid_grade_level = round(
                    0.39 * average + 11.8 * per_word - 15.59, 2
                )
    return result
