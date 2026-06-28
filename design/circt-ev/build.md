# CIRCT Build Instructions

## Why this is needed

`circt_extractverilog.py` requires two components that must be built from source
because `circt-core` on PyPI does not yet publish wheels for Python 3.14:

| Component | Used for |
|-----------|----------|
| `circt-translate` binary | Verilog → MLIR text conversion |
| CIRCT Python bindings (`mlir`, `circt` packages) | MLIR module walking (hw/comb dialects) |

## Prerequisites

```bash
brew install cmake ninja python-setuptools
```

## Step 1 — Initialize LLVM submodule

```bash
cd external/circt
git submodule update --init --recursive
```

Expected download: ~3 GB (LLVM source).

## Step 2 — Configure with CMake

```bash
mkdir external/circt/build
cd external/circt/build

cmake -G Ninja .. \
  -DCMAKE_BUILD_TYPE=Release \
  -DLLVM_ENABLE_PROJECTS="mlir" \
  -DLLVM_TARGETS_TO_BUILD="host" \
  -DCIRCT_BINDINGS_PYTHON_ENABLED=ON \
  -DMLIR_ENABLE_BINDINGS_PYTHON=ON \
  -DLLVM_ENABLE_ASSERTIONS=OFF
```

## Step 3 — Build (30–60 min)

```bash
ninja circt-translate circt-python-bindings
```

## Step 4 — Add Python bindings to PYTHONPATH

Find the generated site-packages directory and add it to your environment:

```bash
# One-time: find the path
find external/circt/build -name "circt" -type d -path "*/site-packages/*" 2>/dev/null

# Add to .env or shell profile
export PYTHONPATH="$PWD/external/circt/build/tools/circt/python:$PYTHONPATH"
```

Or add it to `pyproject.toml` dev dependencies once wheels are available on PyPI.

## Verification

```bash
uv run python -c "import circt; print('CIRCT OK')"
uv run pytest tests/test_circt_extractor.py -v
```

## Troubleshooting

| Error | Fix |
|-------|-----|
| `circt-translate not found` | Add `external/circt/build/bin` to `PATH` |
| `No module named 'circt'` | Set `PYTHONPATH` as above |
| CMake can't find Python 3.14 | Pass `-DPython3_EXECUTABLE=$(which python3)` to cmake |
| `circt-translate --import-verilog` fails | Check that the `slang` frontend was compiled (should be by default) |
