"""Integration test: compare circt_extractverilog vs extractverilog on shared fixtures.

Skipped automatically when CIRCT Python bindings or circt-verilog are not installed.
Run after building CIRCT (see the module docstring in circt_extractverilog.py):
    uv run pytest tests/test_circt_extractor.py -v
"""

import shutil
from pathlib import Path

import pytest

from werilog.editor.circt_extractverilog import (
    _CIRCT_BUILD_BIN,
    _CIRCT_PYTHON,
    extract_verilog_circt,
)
from werilog.editor.extractverilog import extract_verilog

if not _CIRCT_PYTHON:
    pytest.skip("CIRCT Python bindings not installed", allow_module_level=True)

FIXTURE_DIR = (
    Path(__file__).parent.parent / "agent_output" / "data-structure-to-verilog" / "basic"
)
FIXTURE_B01 = FIXTURE_DIR / "example-b01.v"


def _circt_verilog_available() -> bool:
    return bool(
        shutil.which("circt-verilog")
        or ((_CIRCT_BUILD_BIN / "circt-verilog").exists())
    )


@pytest.fixture(autouse=True)
def require_circt_verilog():
    if not _circt_verilog_available():
        pytest.skip("circt-verilog not in PATH or external/circt/build/bin/")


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


# ---------------------------------------------------------------------------
# Regression: port names and output ports (#30)
# ---------------------------------------------------------------------------

AND2 = """\
module and2(input a, input b, output y);
  assign y = a & b;
endmodule
"""


def test_and2_ports_keep_names_and_include_outputs():
    """Ports must keep their source names (not in0/in1) and include outputs."""
    (mod,) = extract_verilog_circt(AND2)
    ports = [(p["name"], p["direction"]) for p in mod["ports"]]
    assert ports == [("a", "input"), ("b", "input"), ("y", "output")]


def test_and2_output_port_is_driven():
    """The hw.output wire must target the output port by name."""
    (mod,) = extract_verilog_circt(AND2)
    assert any(w["target"] == "y" for w in mod["wires"]), mod["wires"]
