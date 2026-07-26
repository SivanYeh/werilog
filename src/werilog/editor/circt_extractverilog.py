"""CIRCT-based Verilog extractor.

Produces the same list[dict] schema as extractverilog.py / VerilogModule.to_dict(),
but parses through CIRCT's MLIR hw/comb dialects instead of regex.

Prerequisites:
  cd external/circt
  git submodule update --init --recursive
  mkdir build && cd build
  cmake -G Ninja ../llvm/llvm -DCMAKE_BUILD_TYPE=Release \\
        -DLLVM_ENABLE_PROJECTS="mlir" -DLLVM_EXTERNAL_PROJECTS=circt \\
        -DLLVM_EXTERNAL_CIRCT_SOURCE_DIR=.. -DLLVM_TARGETS_TO_BUILD="host" \\
        -DCIRCT_BINDINGS_PYTHON_ENABLED=ON -DMLIR_ENABLE_BINDINGS_PYTHON=ON \\
        -DCIRCT_SLANG_FRONTEND_ENABLED=ON
  ninja circt-verilog CIRCTPythonModules
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Build-path helpers
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).resolve().parents[3]
_CIRCT_BUILD_BIN = _REPO_ROOT / "external" / "circt" / "build" / "bin"
_CIRCT_PYTHON_PACKAGES = (
    _REPO_ROOT
    / "external"
    / "circt"
    / "build"
    / "tools"
    / "circt"
    / "python_packages"
    / "circt_core"
)

_BUILD_HINT = (
    "\nCIRCT not found. See the build instructions in this module's docstring\n"
    "(cmake needs -DCIRCT_SLANG_FRONTEND_ENABLED=ON and `ninja circt-verilog`),\n"
    "then add external/circt/build/tools/circt/python_packages/circt_core\n"
    "to PYTHONPATH.\n"
)

# ---------------------------------------------------------------------------
# Optional CIRCT Python binding imports
# ---------------------------------------------------------------------------
# Fall back to the locally-built bindings if `circt` isn't already importable
# (i.e. PYTHONPATH wasn't set) — avoids requiring manual env setup.
if _CIRCT_PYTHON_PACKAGES.is_dir() and str(_CIRCT_PYTHON_PACKAGES) not in sys.path:
    sys.path.insert(0, str(_CIRCT_PYTHON_PACKAGES))

try:
    import circt
    import circt.ir as ir
    from circt.passmanager import PassManager
    from circt.dialects import hw, comb

    _CIRCT_PYTHON = True
except ImportError:
    _CIRCT_PYTHON = False


def _find_tool(name: str) -> str | None:
    tool = shutil.which(name)
    if tool:
        return tool
    candidate = _CIRCT_BUILD_BIN / name
    return str(candidate) if candidate.exists() else None


def _verilog_to_mlir_text(verilog_path: str) -> str:
    """Run circt-verilog and return the MLIR text."""
    tool = _find_tool("circt-verilog")
    if not tool:
        raise RuntimeError(_BUILD_HINT)

    result = subprocess.run(
        [tool, verilog_path],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"circt-verilog failed (exit {result.returncode}):\n{result.stderr}"
        )
    return result.stdout


# ---------------------------------------------------------------------------
# Schema construction helpers
# ---------------------------------------------------------------------------

def _attr_str(attr) -> str:
    """Unwrap an MLIR StringAttr to a plain Python str."""
    return str(attr).strip('"')


def _vector_from_type(mlir_type) -> str | None:
    """Return 'N:0' width string for integer types wider than 1 bit, else None."""
    try:
        width = ir.IntegerType(mlir_type).width
        return f"{width - 1}:0" if width > 1 else None
    except Exception:
        return None


def _value_name(value) -> str:
    """Best-effort readable name for an MLIR SSA value."""
    try:
        name = value.get_name()
        return name.lstrip("%") if name else f"v{id(value)}"
    except Exception:
        return f"v{id(value)}"


OP_MAP = {
    "comb.xor": "xor",
    "comb.and": "&",
    "comb.or": "|",
    "comb.mux": "mux",
    "comb.not": "~",
}


def _process_body_op(op, mod_dict: dict) -> None:
    """Map one CIRCT body op into mod_dict (elements/wires/instances)."""
    op_name = op.operation.name

    if op_name == "hw.instance":
        # hw.instance "inst_name" @module_type(port: value, ...) -> (port: type, ...)
        attrs = dict(op.operation.attributes)
        inst_name = _attr_str(attrs.get("instanceName", attrs.get("sym_name", "")))
        mod_type = _attr_str(attrs.get("moduleName", ""))

        arg_names_attr = attrs.get("argNames", None)
        connections = {}
        for i, operand in enumerate(op.operation.operands):
            port_name = (
                _attr_str(arg_names_attr[i]) if arg_names_attr else f"port{i}"
            )
            connections[port_name] = _value_name(operand)

        mod_dict["instances"].append({
            "type": "instance",
            "module_type": mod_type,
            "name": inst_name,
            "connections": connections,
            "ports": [],
        })

        # Output wires: instance results → named signals
        result_names_attr = attrs.get("resultNames", None)
        for i, result in enumerate(op.operation.results):
            port_name = (
                _attr_str(result_names_attr[i]) if result_names_attr else f"out{i}"
            )
            mod_dict["wires"].append({
                "type": "wire",
                "target": _value_name(result),
                "source": f"{inst_name}.{port_name}",
            })

    elif op_name in OP_MAP:
        op_key = OP_MAP[op_name]
        result = op.operation.results[0]
        out_name = _value_name(result)
        inputs = [_value_name(o) for o in op.operation.operands]

        el: dict = {
            "type": "element",
            "op": op_key,
            "in": inputs,
            "out": out_name,
        }
        if op_key in ("~", "not"):
            el["svg"] = "svgs/NOT-gate.svg"
        mod_dict["elements"].append(el)
        mod_dict["wires"].append({
            "type": "wire",
            "target": out_name,
            "source": f"{op_key}_{out_name}",
        })

    elif op_name == "hw.output":
        # hw.output links output-port values to their named results
        for i, operand in enumerate(op.operation.operands):
            mod_dict["wires"].append({
                "type": "wire",
                "target": f"__hw_out_{i}",
                "source": _value_name(operand),
            })


def _extract_hw_module(top_op) -> dict:
    """Convert one hw.module op into the standard schema dict."""
    attrs = dict(top_op.operation.attributes)
    name = _attr_str(attrs.get("sym_name", "unknown"))

    mod_dict: dict = {
        "type": "module",
        "name": name,
        "ports": [],
        "elements": [],
        "wires": [],
        "submodules": [],
        "instances": [],
        "declared_wires": [],
    }

    # Ports live in the module's entry block arguments (inputs) and
    # resultNames attribute (outputs).
    body_block = top_op.operation.regions[0].blocks[0]

    arg_names_attr = attrs.get("argNames", None)
    for i, block_arg in enumerate(body_block.arguments):
        port_name = (
            _attr_str(arg_names_attr[i]) if arg_names_attr else f"in{i}"
        )
        mod_dict["ports"].append({
            "type": "port",
            "name": port_name,
            "direction": "input",
            "vector": _vector_from_type(block_arg.type),
        })

    result_names_attr = attrs.get("resultNames", None)
    result_types_attr = attrs.get("resultTypes", None)
    if result_names_attr:
        for i, rname in enumerate(result_names_attr):
            rtype = result_types_attr[i] if result_types_attr else None
            mod_dict["ports"].append({
                "type": "port",
                "name": _attr_str(rname),
                "direction": "output",
                "vector": _vector_from_type(rtype) if rtype is not None else None,
            })

    for op in body_block.operations:
        _process_body_op(op, mod_dict)

    return mod_dict


def _extract_from_mlir_module(mlir_module) -> list[dict]:
    """Walk the top-level MLIR module and collect hw.module dicts."""
    modules = []
    for op in mlir_module.body.operations:
        if op.operation.name == "hw.module":
            modules.append(_extract_hw_module(op))
    return modules


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_verilog_circt(verilog_text: str) -> list[dict]:
    """Parse Verilog via CIRCT and return a list[dict] matching VerilogModule.to_dict().

    Requires:
      - circt-verilog in PATH or external/circt/build/bin/
      - CIRCT Python bindings (circt_core) on sys.path
    """
    if not _CIRCT_PYTHON:
        raise ImportError("CIRCT Python bindings (circt package) not found." + _BUILD_HINT)

    with tempfile.NamedTemporaryFile(suffix=".v", mode="w", delete=False) as fh:
        fh.write(verilog_text)
        verilog_path = fh.name

    try:
        mlir_text = _verilog_to_mlir_text(verilog_path)
        with ir.Context() as ctx:
            circt.register_dialects(ctx)
            mlir_module = ir.Module.parse(mlir_text, ctx)
            return _extract_from_mlir_module(mlir_module)
    finally:
        Path(verilog_path).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# CLI entry point — mirrors extractverilog.py usage
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Extract Verilog modules to JSON using CIRCT"
    )
    parser.add_argument("verilog_file", help="Input .v file")
    parser.add_argument(
        "-o", "--output", default="output.json", help="Output JSON file (default: output.json)"
    )
    args = parser.parse_args()

    verilog_path = Path(args.verilog_file)
    if not verilog_path.exists():
        print(f"File not found: {verilog_path}", file=sys.stderr)
        sys.exit(1)

    verilog_text = verilog_path.read_text()
    modules = extract_verilog_circt(verilog_text)

    Path(args.output).write_text(json.dumps(modules, indent=4))
    print(f"Extracted {len(modules)} module(s) → {args.output}")
