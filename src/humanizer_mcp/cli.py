import argparse
import os
import stat
import sys
from collections.abc import Sequence
from functools import partial
from pathlib import Path
from tempfile import NamedTemporaryFile

import anyio
from pydantic import ValidationError

from . import __version__
from .config import Settings, read_settings
from .contracts import (
    Analysis,
    Envelope,
    HumanizeOptions,
    PairOptions,
    ReadabilityOptions,
    Rewrite,
    RuleQuery,
    TextOptions,
)
from .errors import EditorialError, ErrorCode
from .services import EditorialService, configured_service

LANGUAGES = ("auto", "es-ES", "en-US", "en-GB")
FORMATS = ("auto", "plain", "markdown")
PROFILES = (
    "neutral",
    "technical",
    "business",
    "email",
    "blog",
    "conversational",
    "academic",
    "marketing",
    "legal",
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="humanizer", description="Analyze and edit Spanish or English prose."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "analyze",
        "readability",
        "rewrite",
        "plan",
        "validate",
        "compare",
        "rules",
        "profiles",
        "capabilities",
    ):
        child = commands.add_parser(name)
        child.add_argument("--json", action="store_true", help="Write structured JSON.")
        if name in {"rules", "analyze", "readability", "rewrite", "plan", "validate", "compare"}:
            child.add_argument("--language", choices=LANGUAGES, default="auto")
        if name in {"analyze", "readability", "rewrite", "plan", "validate", "compare"}:
            child.add_argument("--format", choices=FORMATS, default="auto")
        if name in {"analyze", "readability", "rewrite", "plan"}:
            child.add_argument("--file", default="-", help="UTF-8 input file or - for stdin.")
        if name in {"analyze", "rewrite", "plan", "validate", "compare"}:
            child.add_argument("--profile", choices=PROFILES, default="neutral")
            child.add_argument("--protect", dest="protected_terms", action="append", default=[])
            child.add_argument(
                "--length-mode", choices=("preserve", "concise", "expand"), default="preserve"
            )
        if name in {"analyze", "rewrite", "plan"}:
            child.add_argument(
                "--intensity",
                choices=("conservative", "balanced", "strong"),
                default="conservative",
            )
        if name == "rewrite":
            child.add_argument("--mode", choices=("local", "provider"), default="local")
            child.add_argument(
                "--in-place",
                action="store_true",
                help="Atomically replace the input file after validation.",
            )
        if name in {"validate", "compare"}:
            child.add_argument("--original", required=True)
            child.add_argument("--candidate", required=True)
        if name == "rules":
            child.add_argument("--category")
            child.add_argument("--limit", type=int, default=50)
            child.add_argument("--cursor")
    return parser


def _read(filename: str, limit: int) -> str:
    if filename == "-":
        data = sys.stdin.buffer.read(limit + 1)
    else:
        with Path(filename).open("rb") as source:
            data = source.read(limit + 1)
    if len(data) > limit:
        raise EditorialError(ErrorCode.LIMIT_EXCEEDED, f"Use at most {limit} UTF-8 bytes.")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise EditorialError(
            ErrorCode.INVALID_ARGUMENT, "Input must be encoded in UTF-8."
        ) from None


def _atomic_write(path: Path, original: str, updated: str) -> None:
    original_info = path.lstat()
    if not stat.S_ISREG(original_info.st_mode):
        raise EditorialError(
            ErrorCode.INVALID_ARGUMENT, "In-place editing requires a regular file."
        )
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="wb", prefix=".humanizer-", dir=path.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(updated.encode("utf-8"))
            os.fchmod(handle.fileno(), stat.S_IMODE(original_info.st_mode) & 0o777)
            handle.flush()
            os.fsync(handle.fileno())
        current = path.lstat()
        if (
            not os.path.samestat(original_info, current)
            or current.st_size != original_info.st_size
            or current.st_mtime_ns != original_info.st_mtime_ns
            or _read(str(path), len(original.encode("utf-8"))) != original
        ):
            raise EditorialError(
                ErrorCode.VALIDATION_FAILED, "The input file changed while editing."
            )
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _run(args: argparse.Namespace, settings: Settings) -> Envelope:
    service = (
        configured_service(settings)
        if args.command == "rewrite" and args.mode == "provider"
        else EditorialService(settings)
    )
    if args.command == "profiles":
        return service.list_profiles()
    if args.command == "capabilities":
        return configured_service(settings).get_capabilities()
    if args.command == "rules":
        return service.list_language_rules(
            RuleQuery(
                language=args.language,
                category=args.category,
                cursor=args.cursor,
                limit=args.limit,
            )
        )

    context = {"language": args.language, "format": args.format}
    if args.command == "readability":
        return service.compute_readability(
            ReadabilityOptions(
                text=_read(args.file, settings.max_bytes),
                **context,
            )
        )
    editorial = {
        "profile": args.profile,
        "protected_terms": args.protected_terms,
        "length_mode": args.length_mode,
    }
    if args.command in {"validate", "compare"}:
        if args.original == args.candidate == "-":
            raise EditorialError(ErrorCode.INVALID_ARGUMENT, "Use stdin for at most one input.")
        pair = PairOptions(
            original=_read(args.original, settings.max_bytes),
            candidate=_read(args.candidate, settings.max_bytes),
            **context,
            **editorial,
        )
        return (
            service.validate_rewrite(pair)
            if args.command == "validate"
            else service.compare_texts(pair)
        )
    if (
        args.command == "rewrite"
        and args.in_place
        and (args.file == "-" or not stat.S_ISREG(Path(args.file).lstat().st_mode))
    ):
        raise EditorialError(
            ErrorCode.INVALID_ARGUMENT, "In-place editing requires a regular input file."
        )
    text = _read(args.file, settings.max_bytes)
    if args.command == "rewrite":
        options = HumanizeOptions(
            text=text, mode=args.mode, intensity=args.intensity, **context, **editorial
        )
        result = (
            service.humanize_local(options)
            if args.mode == "local"
            else anyio.run(partial(service.humanize_text, options))
        )
        if args.in_place and result.status == "ok":
            _atomic_write(Path(args.file), text, result.text)
        return result
    editorial_options = TextOptions(text=text, intensity=args.intensity, **context, **editorial)
    return (
        service.analyze_text(editorial_options)
        if args.command == "analyze"
        else service.build_rewrite_plan(editorial_options)
    )


def _display(result: Envelope, as_json: bool) -> None:
    if as_json:
        print(result.model_dump_json())
    elif isinstance(result, Rewrite):
        sys.stdout.buffer.write(result.text.encode("utf-8"))
        for warning in result.warnings:
            print(warning, file=sys.stderr)
    elif isinstance(result, Analysis):
        print(
            f"{result.language.resolved} · {result.metrics.words} words · {result.total_findings} findings"
        )
        for finding in result.findings:
            print(f"{finding.span.start}:{finding.span.end}  {finding.rule_id}  {finding.message}")
    else:
        print(result.model_dump_json(indent=2))


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = _run(args, read_settings())
        _display(result, args.json)
    except EditorialError as error:
        print(str(error), file=sys.stderr)
        return 3 if error.code == ErrorCode.VALIDATION_FAILED else 2
    except (ValidationError, OSError):
        print("INVALID_ARGUMENT: Unable to read the input or invalid options.", file=sys.stderr)
        return 2
    return 3 if getattr(result, "status", None) == "validation_failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
