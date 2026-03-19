"""
staticembed — Go-style file embedding for Python.

Embed static files into generated Python modules at build time.
At runtime, everything is in-memory — zero filesystem access.

Quick start::

    from staticembed import embed_files

    embed_files({
        "SCHEMA": "sql/schema.sql",
        "TEMPLATES": "templates/*.html",
    })

Go equivalent mapping::

    //go:embed schema.sql          →  # staticembed: schema.sql
    //go:embed static/*            →  # staticembed: static/*
    //go:embed templates/*.html    →  # staticembed: templates/*.html
"""

from __future__ import annotations

from staticembed._core import (
    EmbedDirective,
    EmbedEntry,
    EmbedSpec,
    embed_files,
    embed_from_source,
    generate,
    parse_directives,
    resolve_files,
)

__version__ = "0.1.0"

__all__ = [
    "EmbedDirective",
    "EmbedEntry",
    "EmbedSpec",
    "embed_files",
    "embed_from_source",
    "generate",
    "parse_directives",
    "resolve_files",
    "__version__",
]
