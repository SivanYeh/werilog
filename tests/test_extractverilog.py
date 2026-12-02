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
