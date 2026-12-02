"""Regex extractor: ANSI-style port headers and always blocks."""

from werilog.editor.extractverilog import extract_verilog


def _ports(code):
    (mod,) = extract_verilog(code)
    return [(p.name, p.direction, p.vector) for p in mod.get_ports()]


def test_comma_list_inherits_direction():
    """README demo: `input wire clk, reset` declares two inputs."""
    code = """
module program_counter (
    input wire clk, reset,
    output reg [31:0] pc
);
endmodule
"""
    assert _ports(code) == [
        ("clk", "input", None),
        ("reset", "input", None),
        ("pc", "output", "31:0"),
    ]


def test_one_line_header():
    code = "module and2(input a, b, output y);\n  assign y = a & b;\nendmodule\n"
    assert _ports(code) == [("a", "input", None), ("b", "input", None), ("y", "output", None)]


def test_vector_is_inherited():
    code = "module m(input [7:0] x, z, output y);\nendmodule\n"
    assert _ports(code) == [("x", "input", "7:0"), ("z", "input", "7:0"), ("y", "output", None)]


# ---------------------------------------------------------------------------
# always blocks become one opaque "always" element per assigned reg
# ---------------------------------------------------------------------------

ADD_PC = """
module program_counter (
    input wire clk, reset,
    output reg [31:0] pc
);
    always @(posedge clk) begin
        if (reset) pc <= 32'h0;
        else       pc <= pc + 32'd4; // Move to next instruction
    end
endmodule
"""


def test_always_block_becomes_element():
    (mod,) = extract_verilog(ADD_PC)
    d = mod.to_dict()
    assert [(e["op"], e["in"], e["out"]) for e in d["elements"]] == [
        ("always", ["clk", "reset", "pc"], "pc"),
    ]
    assert {"type": "wire", "target": "pc", "source": "always_pc"} in d["wires"]
    assert d["instances"] == []


def test_always_round_trip_declares_reg_and_keeps_block():
    (mod,) = extract_verilog(ADD_PC)
    code = mod.to_verilog()
    assert "output reg [31:0] pc" in code
    assert "always @(posedge clk) begin" in code
    assert code.count("always") == 1


def test_combinational_always_with_two_outputs():
    code = """
module m(input a, b, output reg x, y);
    always @(*) begin
        x = a & b;
        y = a | b;
    end
endmodule
"""
    (mod,) = extract_verilog(code)
    els = [(e.op_type, e.inputs, e.output) for e in mod.get_elements()]
    assert els == [("always", ["a", "b"], "x"), ("always", ["a", "b"], "y")]
    assert mod.to_verilog().count("always @(*)") == 1


# ---------------------------------------------------------------------------
# Round trip: the Tk editor regenerates its starting code with to_verilog()
# ---------------------------------------------------------------------------

import os
import shutil
import subprocess
from pathlib import Path

import pytest

INIT_V = Path(__file__).parent.parent / "src" / "werilog" / "editor" / "init.v"


def _round_trip(code):
    return "\n\n".join(m.to_verilog() for m in extract_verilog(code))


def test_round_trip_keeps_wire_declarations_and_infix_and():
    code = _round_trip(INIT_V.read_text())
    assert "wire intermediate_connection;" in code
    assert "wire c2;" in code
    assert "assign result = data_in & data_in2;" in code
    assert "&(" not in code


@pytest.mark.skipif(not shutil.which("iverilog"), reason="iverilog not installed")
def test_round_trip_of_init_v_compiles(tmp_path):
    out = tmp_path / "init_roundtrip.v"
    out.write_text(_round_trip(INIT_V.read_text()))
    result = subprocess.run(["iverilog", "-t", "null", "-o", os.devnull, str(out)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
