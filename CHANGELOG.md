# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-03-18

### Added

- Core embedding engine with `embed_files()` and `embed_from_source()` APIs
- Go-style `# staticembed:` directive parsing from Python source files
- Glob pattern support (single file → variable, glob → `dict[str, bytes|str]`)
- Optional zlib compression (`--compress` / `compress` flag)
- UTF-8 string decoding (`--string` / `string` flag)
- Binary-safe base64 encoding for any file type
- SHA-256 manifest in generated modules for cache invalidation
- AST validation of generated code
- CLI with `generate` and `inspect` commands
- Full test suite with pytest
- PEP 561 type stubs (`py.typed`)
