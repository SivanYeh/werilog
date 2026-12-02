# Werilog
> [!WARNING]
> Werilog is early and changes often. A change can remove or replace a feature, a data format or a setup step. Some features below are planned and not built yet (see [Status](#status)). If you depend on Werilog, note the commit you use. Before you update, read the PRs that have `!` after the type in the title, for example `feat!:`. These are breaking changes.

## Description
Werilog(Web Verilog) is a browser-based environment for Hardware Description Languages (HDL) designed to lower the barrier to hardware design. The goal is to bring Icarus Verilog into a web interface and remove the "local environment tax" for students and devs.

In a traditional setup, writing a core component like a RISC-V Program Counter requires a complex toolchain. In Werilog, you can define it instantly.

Use the simplest module [Add PC] for example:
```Verilog
module program_counter (
    input wire clk, reset,
    output reg [31:0] pc
);
    always @(posedge clk) begin
        if (reset) pc <= 32'h0;
        else       pc <= pc + 32'd4; // Move to next instruction
    end
endmodule
```
Werilog generates the diagram for the module (Tk editor shown):

![program_counter diagram: clk and reset feed an always block that drives pc[31:0], with pc fed back into the block](./img/examples/program_counter.png)

The `always` block is drawn as one box, and the loop under it is `pc` fed back into the block (`pc + 4`).

### More examples
Step-by-step walk-throughs are in [docs/examples.md](docs/examples.md):
- [Two modules wired together](docs/examples.md#2-two-modules-wired-together) (`dataset/example-verilog/connect/c01.v`): instances, nested blocks, and a wire between them.
- [Edit in the diagram, get code](docs/examples.md#3-edit-in-the-diagram-get-code): drag between ports to write an `assign`, with Ctrl/Cmd+Z to undo.
- [Import a hand-drawn diagram (PNG)](docs/examples.md#4-import-a-hand-drawn-diagram-png): turn a photo of a sketch into Verilog with a local vision model (Apple Silicon).

## Status

| Feature | Status |
|---|---|
| **Diagram View**: live visualization of HDL code into interactive logic schematics | Working for simple flat modules (regex parser), in both the Tk editor and the web app. Each `always` block is drawn as one box; breaking it down into registers, adders and muxes is part of [#25](https://github.com/werispace/werilog/issues/25). A CIRCT-based parser is experimental ([#23](https://github.com/werispace/werilog/pull/23)). |
| **AI Agent**: makes XPU (e.g. CPU, GPU, NPU, TPU) design semi-automatic. Added on 3/13/2026 after discussion with Prof. Ouhyoung and Prof. Cheng | Working: diagram analysis in the Tk editor (needs a Gemini API key). |
| **Simulation**: run iverilog on your code, first on the server, later in the browser via WebAssembly | Planned |
| **Assembly View**: a dedicated RISC-V inspector to bridge the gap between RTL and software | Planned |

## Roadmap
Work is tracked as epics on GitHub:
- [#25](https://github.com/werispace/werilog/issues/25) Netlist IR as the contract between parser and UI
- [#26](https://github.com/werispace/werilog/issues/26) Component registry and data-driven renderer
- [#27](https://github.com/werispace/werilog/issues/27) Shared layout engine
- [#28](https://github.com/werispace/werilog/issues/28) Simulation and understanding the compiler
- [#29](https://github.com/werispace/werilog/issues/29) Specs in the repo and traceability

## How to Run

Optional: install [Icarus Verilog](https://github.com/steveicarus/iverilog) (`brew install icarus-verilog` on macOS) so both editors report real syntax errors (e.g. a missing `end`) with line numbers. Without it, only basic structural checks run.

### Local Diagram Editor
The project now includes a local desktop prototype for the Verilog Diagram Editor using Tkinter. 

Before running the editor, you need to configure your environment variables for AI agent features. Copy `.env.example` to `.env` and set a valid Gemini API key (you can get one at [Google AI Studio](https://ai.google.dev/gemini-api/docs/api-key)):
```bash
cp .env.example .env
# Edit .env to add your GEMINI_API_KEY
```
To launch it, simply run:
```bash
uv run python main.py editor
```
For more details, see the editor's [README](src/werilog/editor/README.md).

### WebGL Web Application
The project also includes a browser-based WebGL application that visualizes the circuits dynamically.
To launch the backend server and web UI, run:
```bash
uv run python main.py webapp
```
Then navigate to `http://127.0.0.1:8000` in your browser.
For more detailed information on its architecture and tests, see the webapp's [README](src/werilog/webapp/README.md).

## How to Contribute
Werilog is a personal, learning-first project, so the way it's built matters as much as what it does. Contributions are welcome: open an issue first (or pick one from the [Roadmap](#roadmap)) so we can agree on the idea, then send a small PR that does one thing and explains *why*. Small steps are easier to review and easier to learn from. PR titles use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`); add `!` for breaking changes (e.g. `feat!:`). Questions and "how does this work?" issues are just as welcome as code.

References:
- for verilog:
https://github.com/steveicarus/iverilog
- for assembly:
https://www.cs.cornell.edu/courses/cs3410/2019sp/riscv/interpreter/
- for knowledge:
Patterson, D. A., Hennessy, J. L. (2020). Computer Organization and Design RISC-V Edition: The Hardware Software Interface. Netherlands: Morgan Kaufmann.
