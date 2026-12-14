# Robin — Windows Port

A native Windows port of [Robin](https://github.com/apurvsinghgautam/robin),
the AI-powered dark web OSINT tool by
[Apurv Singh Gautam](https://github.com/apurvsinghgautam). Upstream Robin
targets Linux and Docker (`apt install tor`, a bash `entrypoint.sh`, a
container image). This fork keeps all of Robin's functionality and adds
what Windows needs: batch-file setup/launchers and a Python launcher that
finds and starts `tor.exe`, waits for it to bootstrap, and serves the web
UI — no WSL, no Docker, no admin rights.

The Linux/Docker paths are untouched and still work. Windows-specific
pieces:

| File | Purpose |
|---|---|
| `setup-windows.bat` | One-time setup: checks Python, creates `.venv`, installs `requirements.txt`, creates `.env` |
| `run-windows.bat` | Starts Tor + the web UI (or `--mcp` for the MCP server) |
| `robin_windows.py` | The launcher: finds `tor.exe`, starts it, waits for bootstrap, launches Streamlit |

## Requirements

- Windows 10/11
- Python 3.10 or newer — https://www.python.org/downloads/
  (tick **"Add python.exe to PATH"** during install)
- Tor, one of:
  - **Tor Expert Bundle** (recommended) —
    https://www.torproject.org/download/tor/ — extract it so `tor.exe`
    sits at `tor\tor.exe` inside this folder, or
  - **Tor Browser** installed in your user folder (Robin finds it), or
  - `tor.exe` anywhere on your `PATH`, or point `ROBIN_TOR_EXE` at it.
- One LLM API key (OpenAI, Anthropic, Google, Mistral, or OpenRouter),
  **or** [Ollama](https://ollama.com/download/windows) running locally —
  no key needed for Ollama.

## Install & run

```bat
setup-windows.bat   :: once
run-windows.bat     :: every time
```

Then open http://localhost:8501 if your browser doesn't open by itself.
Stop Robin with Ctrl+C in the console window. Tor keeps running in the
background for the next launch; end `tor.exe` in Task Manager if you want
it fully stopped.

For the MCP server instead of the web UI: `run-windows.bat --mcp`.

## Configuration

`setup-windows.bat` copies `.env.example` to `.env`. Add **one** API key
there (no quotes around values). Everything else has a working default.
Two defaults differ from the Docker install, handled automatically by the
launcher:

- Ollama is expected at `http://127.0.0.1:11434` (upstream defaults to
  `host.docker.internal`, which only exists inside a container).
- Tor's notice log is written to `tor-notices.log` next to Robin, so the
  UI can tell "port open" from "actually bootstrapped".

## Troubleshooting

- **"Python was not found"** — reinstall Python with "Add python.exe to
  PATH" ticked, or make sure the `py` launcher is installed.
- **"tor.exe not found"** — extract the Tor Expert Bundle into a `tor`
  folder here (so `tor\tor.exe` exists), or set `ROBIN_TOR_EXE`.
- **Searches reach few/no engines** — Tor may still be bootstrapping;
  wait a minute and retry. Check `tor-notices.log` for
  `Bootstrapped 100%`. Some networks block Tor; a Tor bridge may be
  needed (see the Tor Project's documentation).
- **No models listed** — your `.env` key is missing/placeholder, or
  Ollama isn't running. One real key is enough.
- **Port 8501 already in use** — run
  `.venv\Scripts\python.exe robin_windows.py --port 8502`.
- **`pip install` fails** — check your connection and re-run
  `setup-windows.bat`; it is safe to run repeatedly.

## Attribution & license

Robin is © its original author and contributors, released under the MIT
License (see `LICENSE`, kept unchanged). This repository is a fork/port:
the Windows launcher, batch files, and this document were added on top of
upstream Robin; all investigation logic is upstream's. Upstream project:
https://github.com/apurvsinghgautam/robin

## Disclaimer

> This tool is intended for educational and lawful investigative purposes
> only. Accessing or interacting with certain dark web content may be
> illegal depending on your jurisdiction. The author is not responsible
> for any misuse of this tool or the data gathered using it.
>
> Use responsibly and at your own risk. Ensure you comply with all
> relevant laws and institutional policies before conducting OSINT
> investigations.
>
> Additionally, Robin leverages third-party APIs (including LLMs). Be
> cautious when sending potentially sensitive queries, and review the
> terms of service for any API or model provider you use.
