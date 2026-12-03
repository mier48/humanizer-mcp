"""Editorial analysis and conservative text revision."""

from importlib.metadata import PackageNotFoundError, version
from typing import Final

try:
    __version__ = version("humanizer-mcp")
except PackageNotFoundError:
    __version__ = "0.1.0"

SCHEMA_VERSION: Final = "1.0"
RULESET_VERSION = "1.0.0"
