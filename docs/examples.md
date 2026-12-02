# Examples

Short walk-throughs of what Werilog can do today. Each one works in both apps:

```bash
uv run python main.py editor   # Tk desktop editor: code on the right, diagram on the left
uv run python main.py webapp   # Web app: open http://127.0.0.1:8000
```

Paste the code into the code editor; the diagram updates as you type.
Screenshots below are from the Tk editor.

- [1. Program counter (sequential logic)](#1-program-counter-sequential-logic)
- [2. Two modules wired together](#2-two-modules-wired-together)
- [3. Edit in the diagram, get code](#3-edit-in-the-diagram-get-code)
- [4. Import a hand-drawn diagram (PNG)](#4-import-a-hand-drawn-diagram-png)

---

## 1. Program counter (sequential logic)

```verilog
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

![program_counter in the Tk editor](../img/examples/program_counter.png)

What you see:

- **Ports:** inputs `clk` and `reset` on the left, output `pc[31:0]` on the right.
- **One `always` box** for the whole `always` block. Its inputs are the signals the block reads (`clk`, `reset`, `pc`) and its output is the register it assigns (`pc`).
- **The loop under the box is `pc` fed back into the block**, because the next value is computed from the current one (`pc + 4`). It is the same feedback path as in a textbook datapath (PC → adder → PC).

Not yet: the `always` box isn't broken down into a register, an adder and a reset mux. That needs a real netlist ([#25](https://github.com/werispace/werilog/issues/25)).

Try it: delete the last `end`. The log shows `Line 8: [ERROR] iverilog: syntax error` (needs [Icarus Verilog](https://github.com/steveicarus/iverilog) installed). Deleting `else` is *not* an error: it is valid Verilog, it just means `pc` always counts up and ignores `reset`.

## 2. Two modules wired together

[`dataset/example-verilog/connect/c01.v`](../dataset/example-verilog/connect/c01.v): a `Transmitter` drives a constant `1`, a `Receiver` inverts it, and `gt_Top_Level` instantiates both and connects them with a wire.

```verilog
module Transmitter (
    output wire out1
);
    assign out1 = 1'b1; // Constantly sends a high signal
endmodule

module Receiver(
    input wire data_in,
    output wire result
);
    assign result = ~data_in; // Inverts the received signal
endmodule

module gt_Top_Level (
    output wire final_output
);
    wire intermediate_connection;

    Transmitter Mod1 (
        .out1(intermediate_connection)
    );

    Receiver Mod2 (
        .data_in(intermediate_connection),
        .result(final_output)
    );
endmodule
```

![c01 in the Tk editor](../img/examples/c01.png)

What you see:

- Each module definition gets its own block. `Receiver` shows its NOT gate.
- In `gt_Top_Level`, the instances `Mod1(Transmitter)` and `Mod2(Receiver)` appear as nested blocks, connected through `intermediate_connection`, and `Mod2.result` drives `final_output`.

Not yet: a constant assignment like `assign out1 = 1'b1` isn't drawn, so `Transmitter` looks empty.

## 3. Edit in the diagram, get code

Today the diagram supports one kind of edit: **drag from one port to another to connect them.**

1. Paste this:
   ```verilog
   module wire_demo(input a, output y);
   endmodule
   ```
2. In the diagram, press on the `a` dot and drag to the `y` dot.
3. The code now has `assign y = a;`, and the diagram shows the wire.
4. Press **Ctrl+Z** (**Cmd+Z** on macOS) to undo it; **Ctrl+Shift+Z** / **Cmd+Shift+Z** (or **Ctrl+Y**) to redo. Undo works for typing and diagram edits in both apps.

Not yet: adding gates, registers or modules from the diagram (a component palette). Until then, the program counter above can't be built from the diagram alone.

## 4. Import a hand-drawn diagram (PNG)

Draw a module diagram on paper or a tablet, take a picture, and let a local vision model turn it into Verilog.

1. Click **Import PNG** (toolbar in the Tk editor; also in the web app).
2. Pick an image, for example [`dataset/example-images/example-b02.png`](../dataset/example-images/example-b02.png):

   <img src="../dataset/example-images/example-b02.png" alt="hand-drawn Top-module with Mod1 and Mod2" width="420">

3. Wait for the model. The generated Verilog replaces the code in the editor, and the diagram is redrawn from it.

Requirements:

- An **Apple Silicon Mac**: it runs `mlx-community/Qwen2-VL-7B-Instruct-4bit` locally with MLX.
- **About 4.5 GB** download on first use (cached by Hugging Face afterwards), and enough free memory to load it.
- The result depends on the model: check the generated code before you build on it.

> [!NOTE]
> Not working yet on 8 GB Macs: large images run the GPU out of memory ([#39](https://github.com/werispace/werilog/issues/39)). Until that's fixed, close other apps or use a smaller image.
