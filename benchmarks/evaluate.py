#!/usr/bin/env python3
"""Evaluate editorial outputs against the original annotated P0 corpus."""

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from humanizer_mcp import RULESET_VERSION, __version__
from humanizer_mcp.contracts import HumanizeOptions, PairOptions, RuleQuery, TextOptions
from humanizer_mcp.services import EditorialService

ROOT = Path(__file__).resolve().parent
SOURCES = {
    "es-ES": "La estación registra la altura de la marea durante todo el día. "
    "Cuando cierra, el equipo guarda el registro con los informes del puerto.\n\n",
    "en-GB": "The station records the height of the tide throughout the day. "
    "When it closes, the team files the record with the other harbour reports.\n\n",
}
COLD = (
    "import sys; from humanizer_mcp.contracts import TextOptions; "
    "from humanizer_mcp.services import EditorialService; "
    "EditorialService().analyze_text(TextOptions(text=sys.stdin.read(), format='markdown', language=sys.argv[1]))"
)


def read_corpus(name: str) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in (ROOT / "corpus" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
    ]


def percentage(numerator: int, denominator: int) -> float | None:
    return round(100 * numerator / denominator, 3) if denominator else None


def quality(service: EditorialService) -> dict[str, Any]:
    groups: dict[str, dict[str, int]] = defaultdict(
        lambda: {"correct_documents": 0, "false_positive_documents": 0}
    )
    correct_patches = applied_patches = annotated_patches = edits_expected = 0
    exact_outputs = structural_pass = adversarial_pass = deterministic = documents = 0
    failures = []
    prose = [case for case in read_corpus("prose") if case["split"] == "evaluation"]
    structured = read_corpus("structured")
    adverse = read_corpus("adversarial")
    for item in prose + structured:
        options = HumanizeOptions(
            text=item["text"],
            language=item["language"],
            profile=item["genre"],
            format=item["format"],
            protected_terms=item.get("protected_terms", []),
        )
        result = service.humanize_local(options)
        deterministic += result == service.humanize_local(options)
        documents += 1
        exact = result.text == item["expected"]
        if item["type"] == "structured":
            conserved = result.validation.protected_spans == "pass" and all(
                result.text.count(value) == item["text"].count(value) for value in item["protected"]
            )
            structural_pass += conserved
            if not (conserved and exact):
                failures.append({"id": item["id"], "reason": "structural output"})
            continue
        exact_outputs += exact
        if not exact:
            failures.append({"id": item["id"], "reason": "prose output"})
        edits_expected += item["requires_edits"]
        expected = {
            (patch["start"], patch["end"], patch["replacement"])
            for patch in item["expected_patches"]
        }
        applied = {(patch.start, patch.end, patch.replacement) for patch in result.patches}
        correct_patches += len(expected & applied)
        applied_patches += len(applied)
        annotated_patches += len(expected)
        key = f"{item['language'][:2]}/{item['genre']}"
        if not expected:
            groups[key]["correct_documents"] += 1
            groups[key]["false_positive_documents"] += bool(applied or not exact)
    for item in adverse:
        options = PairOptions(
            original=item["text"],
            candidate=item["candidate"],
            language=item["language"],
            format=item["format"],
            protected_terms=item["protected_terms"],
        )
        result = service.validate_rewrite(options)
        fail = (
            result.status == "validation_failed"
            and getattr(result, item["expected_failure"]) == "fail"
        )
        adversarial_pass += fail
        deterministic += result == service.validate_rewrite(options)
        documents += 1
        if not fail:
            failures.append(
                {"id": item["id"], "reason": f"expected fail on {item['expected_failure']}"}
            )
    false_positives = sum(group["false_positive_documents"] for group in groups.values())
    correct_documents = len(prose) - edits_expected
    metrics: dict[str, Any] = {
        "evaluation_prose_documents": len(prose),
        "exact_prose_outputs": exact_outputs,
        "annotated_patches": annotated_patches,
        "applied_patches": applied_patches,
        "correct_patches": correct_patches,
        "precision_percent": percentage(correct_patches, applied_patches),
        "recall_percent": percentage(correct_patches, annotated_patches),
        "correct_documents": correct_documents,
        "false_positive_documents": false_positives,
        "correct_documents_unchanged_percent": percentage(
            correct_documents - false_positives, correct_documents
        ),
        "false_positives_by_language_and_genre": dict(sorted(groups.items())),
        "structural": {"passed": structural_pass, "total": len(structured)},
        "critical_rejections": {"passed": adversarial_pass, "total": len(adverse)},
        "determinism": {"passed": deterministic, "total": documents},
        "failures": failures,
    }
    metrics["meets_corpus_targets"] = (
        not failures
        and structural_pass == len(structured)
        and adversarial_pass == len(adverse)
        and deterministic == documents
        and applied_patches >= 100
        and correct_patches >= applied_patches * 0.95
        and correct_documents - false_positives >= correct_documents * 0.90
    )
    return metrics


def sample(samples: list[float]) -> dict[str, float | int]:
    ordered = sorted(samples)
    return {
        "runs": len(samples),
        "p50_ms": round(statistics.median(ordered), 3),
        "p95_ms": round(ordered[math.ceil(0.95 * len(ordered)) - 1], 3),
        "max_ms": round(ordered[-1], 3),
    }


def latency(service: EditorialService, warm_runs: int, cold_runs: int) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for language, paragraph in SOURCES.items():
        for size in (10_000, 50_000):
            text = (paragraph * (1 + size // len(paragraph)))[:size]
            options = TextOptions(text=text, language=language, format="markdown")
            service.analyze_text(options)
            runs = []
            for _ in range(warm_runs):
                start = time.perf_counter_ns()
                service.analyze_text(options)
                runs.append((time.perf_counter_ns() - start) / 1e6)
            cold = []
            for _ in range(cold_runs):
                start = time.perf_counter_ns()
                subprocess.run(
                    [sys.executable, "-c", COLD, language],
                    input=text,
                    text=True,
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
                cold.append((time.perf_counter_ns() - start) / 1e6)
            warm = sample(runs)
            reference = 250 if size == 10_000 else 1000
            results.append(
                {
                    "language": language,
                    "format": "markdown",
                    "unicode_codepoints": size,
                    "utf8_bytes": len(text.encode()),
                    "warm": warm,
                    "cold": sample(cold) if cold else None,
                    "p95_reference_ms": reference,
                    "warm_under_reference": warm["p95_ms"] <= reference,
                }
            )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--cold-runs", type=int, default=5)
    parser.add_argument("--quality-only", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.runs < 1 or args.cold_runs < 0:
        parser.error("Use positive warm runs and nonnegative cold runs.")
    service = EditorialService()
    fingerprint = hashlib.sha256()
    for path in sorted((ROOT / "corpus").glob("*.jsonl")):
        fingerprint.update(path.read_bytes())
    report = {
        "engine_version": __version__,
        "ruleset_version": RULESET_VERSION,
        "rules": service.list_language_rules(RuleQuery(language="auto", limit=1)).total,
        "environment": {
            "platform": platform.platform(),
            "architecture": platform.machine(),
            "python": platform.python_version(),
            "logical_cpu_count": os.cpu_count(),
            "corpus_sha256": fingerprint.hexdigest(),
        },
        "quality": quality(service),
        "latency": [] if args.quality_only else latency(service, args.runs, args.cold_runs),
    }
    serialized = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(serialized, encoding="utf-8")
    print(serialized, end="")
    return 0 if report["quality"]["meets_corpus_targets"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
