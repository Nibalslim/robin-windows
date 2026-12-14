"""Windows launcher for Robin — the entrypoint.sh equivalent.

Upstream Robin is launched on Linux/Docker by entrypoint.sh, which starts
Tor, waits for it to bootstrap, warms the model list, and serves the
Streamlit UI. None of that shell script runs on Windows, so this module
does the same job in Python:

  1. Find tor.exe (bundled ``tor\\`` folder, PATH, or Tor Browser install).
  2. Start it with a notice log, unless something already listens on 9050.
  3. Wait for the SOCKS port, then for "Bootstrapped 100%" in the log.
  4. Default Ollama to localhost (upstream defaults to the Docker host
     name, which does not exist outside a container).
  5. Launch the Streamlit UI.

Run via run-windows.bat, or directly:  python robin_windows.py [--mcp]
"""

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOR_PORT = 9050
IS_WINDOWS = sys.platform.startswith("win")


def find_tor(root=ROOT, environ=None, which=shutil.which):
    """Locate the Tor executable, or return None.

    Search order: ROBIN_TOR_EXE override, a ``tor`` folder next to Robin
    (where the Tor Expert Bundle is extracted), PATH, then the usual Tor
    Browser install locations on Windows.
    """
    environ = os.environ if environ is None else environ
    override = environ.get("ROBIN_TOR_EXE")
    if override:
        if Path(override).is_file():
            return Path(override)
        print(f"WARNING: ROBIN_TOR_EXE is set to {override!r} but that "
              "is not a file; ignoring it and searching normally.",
              file=sys.stderr)

    exe = "tor.exe" if IS_WINDOWS else "tor"
    for candidate in (root / "tor" / exe, root / "tor" / "Tor" / exe,
                      root / exe):
        if candidate.is_file():
            return candidate

    on_path = which(exe) or which("tor")
    if on_path:
        return Path(on_path)

    if IS_WINDOWS:
        for base in (environ.get("USERPROFILE"), environ.get("PROGRAMFILES"),
                     environ.get("PROGRAMFILES(X86)")):
            if not base:
                continue
            for rel in ("Tor Browser/Browser/TorBrowser/Tor/tor.exe",
                        "Tor Browser/Browser/TorBrowser/Tor/Tor/tor.exe"):
                candidate = Path(base) / rel
                if candidate.is_file():
                    return candidate
    return None


def port_open(port=TOR_PORT, host="127.0.0.1", timeout=2):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def wait_for_port(port=TOR_PORT, timeout=60, sleep=time.sleep,
                  check=port_open):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check(port):
            return True
        sleep(2)
    return check(port)


def wait_for_bootstrap(log_path, timeout=120, sleep=time.sleep):
    """True once Tor's notice log reports Bootstrapped 100%."""
    if not log_path:
        return True
    deadline = time.monotonic() + timeout
    while True:
        try:
            text = Path(log_path).read_text(encoding="utf-8",
                                            errors="replace")
        except OSError:
            text = ""
        if "Bootstrapped 100%" in text:
            return True
        if time.monotonic() >= deadline:
            return False
        sleep(2)


def start_tor(tor_exe, log_path):
    """Start tor.exe detached from the console's Ctrl+C handling.

    On Windows a child in the same console group gets Ctrl+C too, which
    would kill Tor when the user stops Streamlit; a new process group
    keeps Tor alive for the next run. The data directory lives next to
    Robin so no admin rights or %APPDATA% setup are needed.
    """
    data_dir = ROOT / "tor-data"
    data_dir.mkdir(exist_ok=True)
    args = [str(tor_exe), "--SocksPort", str(TOR_PORT),
            "--DataDirectory", str(data_dir)]
    if log_path:
        # Quote the path: Tor parses the --Log value itself, and an
        # unquoted path containing spaces (e.g. under "Program Files")
        # would be split and misread.
        args += ["--Log", f'notice file "{log_path}"']
    kwargs = {"cwd": str(tor_exe.parent)}
    if IS_WINDOWS:
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    return subprocess.Popen(args, **kwargs)


def ensure_tor(log_path, check_port=port_open, find=find_tor,
               start=start_tor, wait_port=wait_for_port):
    """Make sure Tor is listening. Returns (ready, log_path, started).

    The notice log is truncated only when we actually start Tor: if Tor
    is already running (started by a previous Robin run, which keeps it
    alive on purpose), its log already records "Bootstrapped 100%", and
    wiping it would make every later launch wait out the full bootstrap
    timeout for a line that will never be written again.
    """
    if check_port():
        print(f"Tor already listening on 127.0.0.1:{TOR_PORT}.")
        return True, log_path, False
    tor_exe = find()
    if tor_exe is None:
        print(
            "ERROR: tor.exe not found.\n"
            "Download the Tor Expert Bundle from "
            "https://www.torproject.org/download/tor/ and extract it "
            "so tor.exe sits in a 'tor' folder next to run-windows.bat, "
            "or install Tor Browser, or set ROBIN_TOR_EXE to its path. "
            "See README-WINDOWS.md.",
            file=sys.stderr)
        return False, log_path, False
    if log_path:
        try:
            Path(log_path).write_text("", encoding="utf-8")
        except OSError:
            log_path = None
            os.environ["ROBIN_TOR_LOG"] = ""
    print(f"Starting Tor ({tor_exe})...")
    start(tor_exe, log_path)
    if not wait_port():
        print("ERROR: Tor did not open its SOCKS port in time.",
              file=sys.stderr)
        return False, log_path, True
    return True, log_path, True


def apply_windows_defaults(environ=None):
    """Environment defaults that differ from the Docker install."""
    environ = os.environ if environ is None else environ
    # host.docker.internal only resolves inside a container; a native
    # Windows Ollama listens on localhost.
    environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    environ.setdefault("ROBIN_TOR_LOG", str(ROOT / "tor-notices.log"))
    # Streamlit/httpx on Windows can pick cp1252 and choke on model output.
    environ.setdefault("PYTHONUTF8", "1")
    return environ


def ensure_env_file(root=ROOT):
    env_file = root / ".env"
    example = root / ".env.example"
    if not env_file.exists() and example.exists():
        shutil.copyfile(example, env_file)
        print("Created .env from .env.example — add one API key to it "
              "(or use Ollama locally) before searching.")
        return True
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Launch Robin on Windows")
    parser.add_argument("--mcp", action="store_true",
                        help="run the MCP server instead of the web UI")
    parser.add_argument("--port", type=int, default=8501)
    args = parser.parse_args(argv)

    os.chdir(ROOT)
    apply_windows_defaults()
    ensure_env_file()

    log_path = os.environ.get("ROBIN_TOR_LOG") or None
    ready, log_path, started_tor = ensure_tor(log_path)
    if not ready:
        return 1

    # MCP mode skips the bootstrap wait and model warm-up: the MCP
    # client expects the server promptly, and per-request searches
    # surface Tor readiness themselves.
    if not args.mcp:
        if started_tor:
            print("Waiting for Tor to finish bootstrapping...")
            if not wait_for_bootstrap(log_path):
                print("WARNING: Tor has not reported \"Bootstrapped 100%\" "
                      "yet. Starting anyway; the first search may reach "
                      "fewer engines.")
        elif not wait_for_bootstrap(log_path, timeout=0):
            # Tor was already running before we launched, so it has
            # almost certainly finished bootstrapping; its log may be
            # someone else's (e.g. Tor Browser) and never show the
            # line. Don't stall startup waiting for it.
            print("Tor was already running; skipping bootstrap wait.")
        print("Tor is ready.")
        try:
            import model_registry
            model_registry.refresh(verbose=True)
        except Exception:
            print("Model refresh skipped; using bundled model list.")

    if args.mcp:
        return subprocess.call([sys.executable, "-m", "mcp_server"])
    print(f"Starting Robin at http://localhost:{args.port} ...")
    return subprocess.call(
        [sys.executable, "-m", "streamlit", "run", "ui.py",
         f"--server.port={args.port}", "--server.address=127.0.0.1"])


if __name__ == "__main__":
    raise SystemExit(main())
