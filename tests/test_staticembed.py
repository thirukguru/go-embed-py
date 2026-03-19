"""Tests for staticembed."""

from __future__ import annotations

import tempfile
import textwrap
from pathlib import Path

import pytest

from staticembed import (
    EmbedSpec,
    embed_files,
    embed_from_source,
    generate,
    parse_directives,
    resolve_files,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_tree(root: Path, files: dict[str, str | bytes]) -> None:
    for rel_path, content in files.items():
        p = root / rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content)


def _exec_source(source: str) -> dict:
    ns: dict = {}
    exec(source, ns)  # noqa: S102
    return ns


# ---------------------------------------------------------------------------
# resolve_files
# ---------------------------------------------------------------------------

class TestResolveFiles:
    def test_single_file(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"hello.txt": "Hello, world!"})
        results = resolve_files(tmp_path, "hello.txt")
        assert len(results) == 1
        assert results[0] == ("hello.txt", b"Hello, world!")

    def test_glob(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {
            "sql/a.sql": "SELECT 1;",
            "sql/b.sql": "SELECT 2;",
            "sql/readme.md": "not sql",
        })
        results = resolve_files(tmp_path, "sql/*.sql")
        assert len(results) == 2
        paths = [r[0] for r in results]
        assert "sql/a.sql" in paths
        assert "sql/b.sql" in paths

    def test_recursive_glob(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {
            "a/1.txt": "one",
            "a/b/2.txt": "two",
            "a/b/c/3.txt": "three",
        })
        results = resolve_files(tmp_path, "a/**/*.txt")
        assert len(results) >= 2
        paths = [r[0] for r in results]
        assert "a/b/2.txt" in paths
        assert "a/b/c/3.txt" in paths

    def test_no_match(self, tmp_path: Path) -> None:
        results = resolve_files(tmp_path, "nonexistent/*.xyz")
        assert results == []

    def test_ignores_directories(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"dir/file.txt": "content"})
        results = resolve_files(tmp_path, "dir")
        # "dir" matches the directory itself, but we only return files
        assert all(Path(tmp_path / r[0]).is_file() for r in results)


# ---------------------------------------------------------------------------
# parse_directives
# ---------------------------------------------------------------------------

class TestParseDirectives:
    def test_inline_style(self, tmp_path: Path) -> None:
        src = tmp_path / "app.py"
        src.write_text(textwrap.dedent("""\
            # staticembed: schema.sql
            # staticembed: templates/*.html -> TEMPLATES
            # staticembed: config.json string compress
        """))
        directives = parse_directives(src)
        assert len(directives) == 3

        assert directives[0].pattern == "schema.sql"
        assert directives[0].var_name == "SCHEMA"
        assert not directives[0].as_string
        assert not directives[0].compress

        assert directives[1].pattern == "templates/*.html"
        assert directives[1].var_name == "TEMPLATES"

        assert directives[2].pattern == "config.json"
        assert directives[2].as_string is True
        assert directives[2].compress is True

    def test_annotation_style(self, tmp_path: Path) -> None:
        src = tmp_path / "app.py"
        src.write_text(textwrap.dedent("""\
            # staticembed: sql/schema.sql
            SCHEMA: bytes

            # staticembed: templates/*.html
            TEMPLATES: dict[str, bytes]

            # staticembed: config.json
            CONFIG: str
        """))
        directives = parse_directives(src)
        assert len(directives) == 3
        assert directives[0].var_name == "SCHEMA"
        assert directives[0].as_string is False
        assert directives[1].var_name == "TEMPLATES"
        assert directives[2].var_name == "CONFIG"
        assert directives[2].as_string is True

    def test_no_directives(self, tmp_path: Path) -> None:
        src = tmp_path / "app.py"
        src.write_text("# just a normal comment\nprint('hello')\n")
        assert parse_directives(src) == []

    def test_var_name_from_filename(self, tmp_path: Path) -> None:
        src = tmp_path / "app.py"
        src.write_text("# staticembed: my-data_file.json\n")
        directives = parse_directives(src)
        assert directives[0].var_name == "MY_DATA_FILE"


# ---------------------------------------------------------------------------
# generate
# ---------------------------------------------------------------------------

class TestGenerate:
    def test_single_file_bytes(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"hello.txt": "Hello!"})
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"GREETING": "hello.txt"},
        )
        ns = _exec_source(generate(spec))
        assert ns["GREETING"] == b"Hello!"

    def test_single_file_string(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"hello.txt": "Hello!"})
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"GREETING": "hello.txt"},
            as_string=True,
        )
        ns = _exec_source(generate(spec))
        assert ns["GREETING"] == "Hello!"
        assert isinstance(ns["GREETING"], str)

    def test_glob_produces_dict(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {
            "tpl/a.html": "<h1>A</h1>",
            "tpl/b.html": "<h1>B</h1>",
        })
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"TEMPLATES": "tpl/*.html"},
        )
        ns = _exec_source(generate(spec))
        assert isinstance(ns["TEMPLATES"], dict)
        assert len(ns["TEMPLATES"]) == 2
        assert ns["TEMPLATES"]["tpl/a.html"] == b"<h1>A</h1>"

    def test_compression(self, tmp_path: Path) -> None:
        content = "SELECT * FROM table;\n" * 100
        _make_tree(tmp_path, {"big.sql": content})
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"BIG_SQL": "big.sql"},
            compress=True,
        )
        source = generate(spec)
        assert "_zlib" in source
        ns = _exec_source(source)
        assert ns["BIG_SQL"] == content.encode()

    def test_binary_data(self, tmp_path: Path) -> None:
        binary = bytes(range(256))
        _make_tree(tmp_path, {"data.bin": binary})
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"BINARY": "data.bin"},
        )
        ns = _exec_source(generate(spec))
        assert ns["BINARY"] == binary

    def test_no_match_produces_warning(self, tmp_path: Path) -> None:
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"MISSING": "nonexistent/*.xyz"},
        )
        source = generate(spec)
        assert "WARNING" in source
        assert "nonexistent/*.xyz" in source

    def test_manifest_included(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"x.txt": "test"})
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"X": "x.txt"},
        )
        ns = _exec_source(generate(spec))
        assert "_MANIFEST" in ns
        assert "x.txt" in ns["_MANIFEST"]
        assert ns["_MANIFEST"]["x.txt"]["size"] == 4
        assert len(ns["_MANIFEST"]["x.txt"]["sha256"]) == 64

    def test_generated_code_is_valid_python(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {
            "a.txt": "alpha",
            "dir/b.txt": "bravo",
        })
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"A": "a.txt", "ALL": "**/*.txt"},
            compress=True,
            as_string=True,
        )
        source = generate(spec)
        # Should not raise
        compile(source, "<test>", "exec")

    def test_unicode_content(self, tmp_path: Path) -> None:
        content = "こんにちは世界 🌍 नमस्ते"
        _make_tree(tmp_path, {"unicode.txt": content})
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"UNICODE": "unicode.txt"},
            as_string=True,
        )
        ns = _exec_source(generate(spec))
        assert ns["UNICODE"] == content

    def test_empty_file(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"empty.txt": ""})
        spec = EmbedSpec(
            root_dir=tmp_path,
            output_path=tmp_path / "_embedded.py",
            file_map={"EMPTY": "empty.txt"},
        )
        ns = _exec_source(generate(spec))
        assert ns["EMPTY"] == b""


# ---------------------------------------------------------------------------
# embed_files (convenience API)
# ---------------------------------------------------------------------------

class TestEmbedFiles:
    def test_basic(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"a.txt": "alpha", "b.txt": "bravo"})
        out = embed_files(
            {"A": "a.txt", "B": "b.txt"},
            root_dir=tmp_path,
            output=tmp_path / "_embedded.py",
            as_string=True,
        )
        assert out.exists()
        ns = _exec_source(out.read_text())
        assert ns["A"] == "alpha"
        assert ns["B"] == "bravo"

    def test_with_compression(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"data.txt": "x" * 10000})
        out = embed_files(
            {"DATA": "data.txt"},
            root_dir=tmp_path,
            output=tmp_path / "_embedded.py",
            compress=True,
        )
        # Compressed module should be smaller than raw base64
        source = out.read_text()
        assert "_zlib" in source
        ns = _exec_source(source)
        assert ns["DATA"] == b"x" * 10000


# ---------------------------------------------------------------------------
# embed_from_source
# ---------------------------------------------------------------------------

class TestEmbedFromSource:
    def test_basic(self, tmp_path: Path) -> None:
        _make_tree(tmp_path, {"data.txt": "embedded content"})
        src = tmp_path / "app.py"
        src.write_text(textwrap.dedent("""\
            # staticembed: data.txt
            DATA: bytes
        """))
        out = embed_from_source(src, root_dir=tmp_path, output=tmp_path / "_embedded.py")
        ns = _exec_source(out.read_text())
        assert ns["DATA"] == b"embedded content"

    def test_no_directives_raises(self, tmp_path: Path) -> None:
        src = tmp_path / "empty.py"
        src.write_text("print('no directives here')\n")
        with pytest.raises(ValueError, match="No staticembed directives"):
            embed_from_source(src)


# ---------------------------------------------------------------------------
# CLI (smoke test)
# ---------------------------------------------------------------------------

class TestCLI:
    def test_generate_cli(self, tmp_path: Path) -> None:
        from staticembed._cli import main

        _make_tree(tmp_path, {"hello.txt": "hi"})
        out = tmp_path / "_embedded.py"
        ret = main([
            "generate",
            "--root", str(tmp_path),
            "--output", str(out),
            "-f", "HELLO=hello.txt",
        ])
        assert ret == 0
        assert out.exists()
        ns = _exec_source(out.read_text())
        assert ns["HELLO"] == b"hi"

    def test_inspect_cli(self, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
        from staticembed._cli import main

        _make_tree(tmp_path, {"hello.txt": "hi"})
        ret = main([
            "inspect",
            "--root", str(tmp_path),
            "-f", "HELLO=hello.txt",
        ])
        assert ret == 0
        captured = capsys.readouterr()
        assert "HELLO" in captured.out
        assert "hello.txt" in captured.out

    def test_version(self, capsys: pytest.CaptureFixture) -> None:
        from staticembed._cli import main

        with pytest.raises(SystemExit) as exc_info:
            main(["--version"])
        assert exc_info.value.code == 0
