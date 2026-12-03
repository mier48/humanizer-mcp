import json
import os
import subprocess
import sys

from humanizer_mcp import __version__

SOURCE = "\ufeff## Resumen\r\n\r\nEl farol deja  una sombra junto a la puerta.\r\n"


def cli(tmp_path, *arguments, data=None, module="humanizer_mcp.cli"):
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("HUMANIZER_", "OPENAI_"))
    }
    return subprocess.run(
        [sys.executable, "-m", module, *arguments],
        cwd=tmp_path,
        env=environment,
        input=data,
        capture_output=True,
        timeout=12,
        check=False,
    )


def test_cli_read_and_atomic_in_place_preserve_original_encoding(tmp_path):
    path = tmp_path / "example.md"
    path.write_bytes(SOURCE.encode())
    path.chmod(0o640)
    original_inode = path.stat().st_ino
    analyzed = cli(tmp_path, "analyze", "--language", "es-ES", "--file", str(path), "--json")
    assert analyzed.returncode == 0
    assert json.loads(analyzed.stdout)["findings"][0]["auto_fixable"]
    output = cli(tmp_path, "rewrite", "--mode", "local", "--file", str(path))
    assert output.stdout == SOURCE.replace("  ", " ").encode()
    assert path.read_bytes() == SOURCE.encode()
    applied = cli(tmp_path, "rewrite", "--file", str(path), "--in-place", "--json")
    assert applied.returncode == 0
    assert json.loads(applied.stdout)["status"] == "ok"
    assert path.read_bytes() == output.stdout
    assert path.stat().st_mode & 0o777 == 0o640
    assert path.stat().st_ino != original_inode
    assert not list(tmp_path.glob(".humanizer-*"))


def test_cli_errors_on_validation_failed_unreadable_input_and_symlinks(tmp_path):
    original = tmp_path / "original.txt"
    original.write_text("El filtro no se abre.", encoding="utf-8")
    alias = tmp_path / "alias.txt"
    alias.symlink_to(original)
    result = cli(tmp_path, "rewrite", "--file", str(alias), "--in-place")
    assert result.returncode == 2 and b"INVALID_ARGUMENT" in result.stderr
    result = cli(
        tmp_path,
        "validate",
        "--original",
        str(original),
        "--candidate",
        "-",
        data=b"El filtro se abre.",
    )
    assert result.returncode == 3 and b"validation_failed" in result.stdout
    result = cli(tmp_path, "analyze", "--file", "-", data=b"\xc0\xff")
    assert result.returncode == 2 and b"UTF-8" in result.stderr
    result = cli(tmp_path, "compare", "--original", "-", "--candidate", "-", data=b"x")
    assert result.returncode == 2
    assert cli(tmp_path, "--version").stdout.decode().strip() == __version__


def test_cli_catalog_and_no_auth_public_bind(tmp_path):
    assert json.loads(cli(tmp_path, "profiles", "--json").stdout)["profiles"]
    assert json.loads(cli(tmp_path, "rules", "--language", "es-ES", "--limit", "3").stdout)[
        "next_cursor"
    ]
    assert json.loads(cli(tmp_path, "capabilities", "--json").stdout)["rewrite_modes"] == [
        "local",
        "client",
    ]
    denied = cli(
        tmp_path, "--transport", "http", "--host", "0.0.0.0", module="humanizer_mcp.server"
    )
    assert denied.returncode == 2 and b"AUTH_REQUIRED" in denied.stderr
