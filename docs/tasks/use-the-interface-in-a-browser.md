# Use the interface in a browser

Open the WOMM interface in a browser tab instead of the terminal: useful when
your terminal is small, lacks mouse or colour support, or when you want the
interface beside your documentation.

It is the same interface as `womm` alone, with the same views and keys. If your
terminal suits you, you do not need it.

## 🔧 Prerequisites

- WOMM installed — see [Get started](../get-started.md).
- The `serve` optional dependencies, which are not installed by default:

    ```bash
    uv tool install "womm-cli[serve]"
    ```

## 📝 Steps

1. Start the server from the directory you want to work in:

    ```bash
    womm serve
    ```

    WOMM prints an address and opens it in your default browser. Use
    `--no-open` to only print it, and `--port` if port 8000 is taken.

2. Use the interface. The top line shows the name of the machine and the
   directory it acts on.

3. Press `Ctrl+C` in the terminal to stop. Wait for a running operation to
   finish first: stopping the server stops the interface too.

## What to know before using it

**It acts on the machine that runs `womm serve`.** Paths, created projects, PATH
changes and context menu entries are those of that machine.

**It is only reachable from that machine.** The server listens on `127.0.0.1`,
and the address contains a token drawn at each start. Do not share the address,
and do not publish the port through a proxy: whoever opens it can create files
and run setups under your account. There is no option for remote access.

**Reloading does not interrupt anything.** Closing or reloading the tab leaves
the interface running, with its answers, running operation and journal; opening
the address again brings you back to it. A second tab takes over from the first,
so an operation cannot be started twice. The first tab then shows
*Session ended*, and its **Restart** button takes the interface back.

**The browser keeps a few keys.** `Ctrl+W`, `Ctrl+T` and `Ctrl+N` act on the
browser. `Ctrl+V` pastes from your clipboard, and `Ctrl+C` copies the selected
text.

## ✅ Result

The interface runs in a tab, and stops with the command that started it. After
`q`, **Restart** opens a new one as long as the server runs.

## ➡️ Next steps

- [Commands](../reference/commands.md#womm-serve-options) — the options of
  `womm serve`.
