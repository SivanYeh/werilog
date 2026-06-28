"""Integration test: compare circt_extractverilog vs extractverilog on shared fixtures.

Skipped automatically when CIRCT Python bindings or circt-translate are not installed.
Run after building CIRCT (see design/circt-ev/build.md):
    uv run pytest tests/test_circt_extractor.py -v
"""

import shutil
from pathlib import Path

import pytest

circt = pytest.importorskip("circt", reason="CIRCT Python bindings not installed")
mlir = pytest.importorskip("mlir", reason="MLIR Python bindings not installed")

from werilog.editor.circt_extractverilog import (
    _CIRCT_BUILD_BIN,
    extract_verilog_circt,
)
from werilog.editor.extractverilog import extract_verilog

FIXTURE_DIR = (
    Path(__file__).parent.parent / "agent_output" / "data-structure-to-verilog" / "basic"
)
FIXTURE_B01 = FIXTURE_DIR / "example-b01.v"


def _circt_translate_available() -> bool:
    return bool(
        shutil.which("circt-translate")
        or ((_CIRCT_BUILD_BIN / "circt-translate").exists())
    )


@pytest.fixture(autouse=True)
def require_circt_translate():
    if not _circt_translate_available():
        pytest.skip("circt-translate not in PATH or external/circt/build/bin/")


# ---------------------------------------------------------------------------
# Schema key tests
# ---------------------------------------------------------------------------

REQUIRED_KEYS = {"type", "name", "ports", "elements", "wires", "submodules", "instances", "declared_wires"}


@pytest.mark.parametrize("fixture", [FIXTURE_B01])
def test_circt_output_schema_keys(fixture):
    """CIRCT extractor must return dicts with all required top-level keys."""
    text = fixture.read_text()
    result = extract_verilog_circt(text)
    assert isinstance(result, list), "Expected list output"
    for mod in result:
        missing = REQUIRED_KEYS - mod.keys()
        assert not missing, f"Missing keys in CIRCT output: {missing}"


@pytest.mark.parametrize("fixture", [FIXTURE_B01])
def test_module_names_match(fixture):
    """Module names extracted by both extractors must agree."""
    text = fixture.read_text()
    regex_modules = extract_verilog(text)
    circt_modules = extract_verilog_circt(text)

    regex_names = {m.name for m in regex_modules}
    circt_names = {m["name"] for m in circt_modules}

    assert regex_names == circt_names, (
        f"Module name mismatch — regex: {regex_names}, circt: {circt_names}"
    )


@pytest.mark.parametrize("fixture", [FIXTURE_B01])
def test_port_count_matches(fixture):
    """Port lists from both extractors must have the same length per module."""
    text = fixture.read_text()
    regex_modules = {m.name: m for m in extract_verilog(text)}
    circt_modules = {m["name"]: m for m in extract_verilog_circt(text)}

    for name, circt_mod in circt_modules.items():
        if name in regex_modules:
            regex_ports = regex_modules[name].get_ports()
            circt_ports = circt_mod["ports"]
            assert len(regex_ports) == len(circt_ports), (
                f"Port count mismatch for '{name}': "
                f"regex={len(regex_ports)}, circt={len(circt_ports)}"
            )


@pytest.mark.parametrize("fixture", [FIXTURE_B01])
def test_port_names_and_directions_match(fixture):
    """Port names and directions must agree between extractors."""
    text = fixture.read_text()
    regex_modules = {m.name: m for m in extract_verilog(text)}
    circt_modules = {m["name"]: m for m in extract_verilog_circt(text)}

    for name, circt_mod in circt_modules.items():
        if name not in regex_modules:
            continue
        regex_ports = {p.name: p.direction for p in regex_modules[name].get_ports()}
        circt_ports = {p["name"]: p["direction"] for p in circt_mod["ports"]}
        assert regex_ports == circt_ports, (
            f"Port mismatch for '{name}':\n  regex={regex_ports}\n  circt={circt_ports}"
        )
