#!/usr/bin/env python3
"""start_llama.py - a Claude-CLI-style interactive terminal for a local llama.cpp
server running gpt-oss-120b.

Replaces start_gpt_cli.sh. Uses only the Python standard library.

How it works
------------
* Starts `llama-server` with the gpt-oss-120b GGUF and the same tuning flags as
  start_gpt_cli.sh, unless a healthy server is already listening at --url
  (or one is given with --url). A server this script started is stopped on exit
  unless --keep-server is set.
* Talks to the OpenAI-compatible /v1/chat/completions endpoint with streaming.
* Optional agent tools (read/list/grep/write/edit files, run shell commands) the
  model can call, like Claude Code. Writes and shell commands ask first unless
  --yes is given.

Input from files
----------------
  start_llama.py -f spec.md -f src/app.py          # attach files as context
  start_llama.py -p "summarize" < report.txt       # piped stdin + one-shot prompt
  start_llama.py -p @instructions/task.md          # prompt read from a file
  start_llama.py --prompt-file task.md             # same, then stay interactive
  > explain @src/main.py and @README.md            # @path mentions inline a file
  > /file notes.md                                 # attach a file mid-session
  > /load task.md                                  # send a file as the prompt

Type /help inside the REPL for all commands.
"""
from __future__ import annotations

import argparse
import fnmatch
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

try:  # line editing + history (not available on every platform)
    import readline  # noqa: F401
except ImportError:  # pragma: no cover
    readline = None

# --------------------------------------------------------------------------- #
# Defaults (mirrors start_gpt_cli.sh)
# --------------------------------------------------------------------------- #
DEFAULT_SERVER = os.environ.get("LLAMA_SERVER", str(Path.home() / "llama.cpp/build/bin/llama-server"))
DEFAULT_MODEL_DIR = os.environ.get("LLAMA_MODEL_DIR", str(Path.home() / "models/gpt-oss-120b"))
DEFAULT_URL = os.environ.get("LLAMA_URL", "http://127.0.0.1:8080")
HISTORY_FILE = Path.home() / ".start_llama_history"
SESSION_DIR = Path.home() / ".start_llama" / "sessions"
SERVER_LOG = Path.home() / ".start_llama" / "llama-server.log"
MAX_FILE_BYTES = 512 * 1024          # cap per attached file
MAX_TOOL_OUTPUT = 30_000             # chars returned to the model per tool call

SERVER_FLAGS = [
    "-ngl", "99",
    "-c", "131072",
    "-fa", "on",
    "-ctk", "q8_0",
    "-ctv", "q8_0",
    "--temp", "1.0",
    "--top-p", "1.0",
    "--top-k", "0",
    "-b", "2048",
    "-ub", "512",
    "-t", "10",
    "--jinja",
    "--no-webui",
]

SYSTEM_PROMPT = """You are a helpful coding and analysis assistant running locally in a terminal.
Current working directory: {cwd}
Date: {date}
Be concise and precise. Use Markdown for code. When tools are available, use them to
inspect files instead of guessing, and prefer small targeted edits."""

# --------------------------------------------------------------------------- #
# Terminal styling
# --------------------------------------------------------------------------- #
_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def _c(code: str, s: str) -> str:
    return f"\033[{code}m{s}\033[0m" if _COLOR else s


def dim(s: str) -> str: return _c("2", s)
def bold(s: str) -> str: return _c("1", s)
def cyan(s: str) -> str: return _c("36", s)
def yellow(s: str) -> str: return _c("33", s)
def red(s: str) -> str: return _c("31", s)
def green(s: str) -> str: return _c("32", s)


def eprint(*a, **k):
    print(*a, file=sys.stderr, **k)


# --------------------------------------------------------------------------- #
# llama-server management
# --------------------------------------------------------------------------- #
def server_healthy(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def find_model(model: str | None) -> str:
    if model:
        if not Path(model).is_file():
            sys.exit(red(f"Error: model file not found: {model}"))
        return model
    shards = sorted(glob.glob(os.path.join(DEFAULT_MODEL_DIR, "*.gguf")))
    if not shards:
        sys.exit(red(f"Error: no .gguf model in {DEFAULT_MODEL_DIR}. Download gpt-oss-120b first."))
    return shards[0]  # first shard of a multi-part file


def start_server(args) -> subprocess.Popen | None:
    """Return a Popen if we started a server, None if one was already running."""
    if server_healthy(args.url):
        if not args.quiet:
            eprint(dim(f"Using llama-server already running at {args.url}"))
        return None
    if args.no_start:
        sys.exit(red(f"Error: no llama-server answering at {args.url} (and --no-start given)."))

    binary = args.server_bin
    if not (Path(binary).is_file() and os.access(binary, os.X_OK)):
        binary = shutil.which("llama-server") or ""
    if not binary:
        sys.exit(red("Error: llama-server not found in ~/llama.cpp/build/bin or PATH."))

    if shutil.which("powerprofilesctl"):
        subprocess.run(["powerprofilesctl", "set", "performance"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    from urllib.parse import urlparse
    u = urlparse(args.url)
    host, port = u.hostname or "127.0.0.1", str(u.port or 8080)
    model = find_model(args.model)
    cmd = [binary, "-m", model, "--host", host, "--port", port, "-a", "gpt-oss-120b",
           *SERVER_FLAGS, *args.server_arg]
    SERVER_LOG.parent.mkdir(parents=True, exist_ok=True)
    log = open(SERVER_LOG, "w")
    if not args.quiet:
        eprint(dim(f"Starting llama-server: {Path(model).name} on {host}:{port}  (log: {SERVER_LOG})"))
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    t0 = time.time()
    while True:
        if proc.poll() is not None:
            log.close()
            tail = SERVER_LOG.read_text(errors="replace").splitlines()[-25:]
            sys.exit(red("llama-server exited during startup:\n") + "\n".join(tail))
        if server_healthy(args.url, timeout=1.0):
            break
        if time.time() - t0 > args.startup_timeout:
            stop_server(proc)
            sys.exit(red(f"llama-server did not become healthy within {args.startup_timeout}s. See {SERVER_LOG}"))
        if not args.quiet and sys.stderr.isatty():
            eprint(dim(f"\r  loading model... {int(time.time() - t0)}s"), end="")
        time.sleep(1)
    if not args.quiet:
        eprint(dim(f"\r  model ready in {int(time.time() - t0)}s          "))
    return proc


def stop_server(proc: subprocess.Popen | None):
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=20)
    except Exception:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# File helpers
# --------------------------------------------------------------------------- #
def read_text_file(path: str, max_bytes: int = MAX_FILE_BYTES) -> str:
    p = Path(path).expanduser()
    data = p.read_bytes()
    truncated = len(data) > max_bytes
    data = data[:max_bytes]
    if b"\x00" in data[:8192]:
        raise ValueError(f"{path} looks like a binary file")
    text = data.decode("utf-8", errors="replace")
    if truncated:
        text += f"\n... [truncated at {max_bytes} bytes]"
    return text


def file_block(path: str) -> str:
    text = read_text_file(path)
    return f'<file path="{path}">\n{text}\n</file>'


_AT_RE = re.compile(r'(?<![\w@])@("([^"]+)"|[\w./~+\-]+)')


def expand_mentions(text: str) -> tuple[str, list[str]]:
    """Find @path mentions of existing files; return text plus appended file blocks."""
    attached, blocks = [], []
    for m in _AT_RE.finditer(text):
        raw = m.group(2) or m.group(1)
        raw = raw.rstrip(".,;:)")
        p = Path(raw).expanduser()
        if p.is_file() and raw not in attached:
            try:
                blocks.append(file_block(raw))
                attached.append(raw)
            except Exception as ex:
                eprint(yellow(f"  could not attach {raw}: {ex}"))
    if blocks:
        text = text + "\n\n" + "\n\n".join(blocks)
    return text, attached


# --------------------------------------------------------------------------- #
# Agent tools
# --------------------------------------------------------------------------- #
def _fn(name, desc, props, required):
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props, "required": required}}}


TOOLS = [
    _fn("read_file", "Read a text file. Optionally a line range (1-based, inclusive).",
        {"path": {"type": "string"}, "start_line": {"type": "integer"}, "end_line": {"type": "integer"}},
        ["path"]),
    _fn("list_files", "List files under a directory, optionally filtered by a glob pattern like '*.py'.",
        {"path": {"type": "string"}, "pattern": {"type": "string"}, "max_depth": {"type": "integer"}},
        ["path"]),
    _fn("grep", "Search files for a regular expression. Returns matching lines as path:line:text.",
        {"pattern": {"type": "string"}, "path": {"type": "string"}, "glob": {"type": "string"}},
        ["pattern"]),
    _fn("write_file", "Create or overwrite a text file with the given content.",
        {"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"]),
    _fn("edit_file", "Replace an exact, unique snippet of text in a file with new text.",
        {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}},
        ["path", "old_text", "new_text"]),
    _fn("run_bash", "Run a shell command in the current directory and return stdout/stderr.",
        {"command": {"type": "string"}, "timeout": {"type": "integer"}}, ["command"]),
]

MUTATING = {"write_file", "edit_file", "run_bash"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".idea", "bin", "obj"}


# Permission modes (like the Claude CLI). Cycle with Shift+Tab or /mode.
MODES = {
    "auto": "edits in this folder and shell commands run without asking; risky actions ask",
    "ask": "ask before every file write, edit and shell command",
    "accept-edits": "edits in this folder run without asking; shell commands ask",
    "plan": "read-only: the model can look around and propose a plan, but not change anything",
    "bypass": "never ask (equivalent to --yes); use only in a folder you can restore",
}
MODE_ORDER = ["auto", "ask", "accept-edits", "plan", "bypass"]
DEFAULT_MODE = os.environ.get("START_LLAMA_MODE", "auto")

# Shell commands that auto mode will not run without asking.
RISKY_COMMANDS = [re.compile(p) for p in (
    r"\brm\s+(-\w*\s+)*-\w*[rRf]",           # rm -r / rm -f
    r"\b(sudo|su|doas)\b",
    r"\bgit\s+(push|reset\s+--hard|clean|rebase|filter-branch|branch\s+-D|checkout\s+--\s|restore|stash\s+(drop|clear))",
    r"\b(dd|mkfs\S*|fdisk|parted|wipefs|shred)\b",
    r"\b(shutdown|reboot|poweroff|halt|systemctl|service)\b",
    r"\b(kill|pkill|killall)\b",
    r"\b(chmod|chown|chgrp)\s+(-\w*\s+)*-\w*R",
    r"\b(curl|wget)\b.*\|\s*(ba|z)?sh\b",
    r"\b(curl|wget)\b.*(-d|--data|-F|--form|-T|--upload-file|-X\s*(POST|PUT|DELETE))",
    r"\b(scp|rsync|ssh|sftp|nc|ncat|telnet)\b",
    r"\b(pip3?|uv\s+pip)\s+install\b.*(--user|--break-system-packages)|\bnpm\s+(i|install)\s+-g\b",
    r"\b(apt|apt-get|dnf|yum|pacman|zypper|snap|flatpak|brew)\s+(install|remove|purge|upgrade|erase)",
    r"\bdocker\s+(rm|rmi|system\s+prune|volume\s+rm)",
    r"\b(drop|truncate)\s+(table|database|schema)\b",
    r">\s*/(?!dev/null)",                 # redirect into an absolute path
    r">\s*~",                             # redirect into the home folder
    r":\(\)\s*\{",                         # fork bomb
    r"\beval\b|\bexec\b",
    r"\bfind\b.*\s-(delete|exec)\b",
    r"\bxargs\b.*\brm\b",
)]
SENSITIVE_PARTS = {".git", ".ssh", ".gnupg", ".aws", ".env", ".netrc", ".claude"}


def path_risk(path: str) -> str | None:
    """Why writing to path is risky, or None if it is inside the working folder."""
    try:
        p = Path(path).expanduser().resolve()
        p.relative_to(Path.cwd().resolve())
    except ValueError:
        return "outside the working folder"
    except Exception as ex:
        return f"unresolvable path ({ex})"
    if any(part in SENSITIVE_PARTS or part.startswith(".env") for part in p.parts):
        return "sensitive file"
    return None


def command_risk(command: str) -> str | None:
    for rx in RISKY_COMMANDS:
        m = rx.search(command)
        if m:
            return f"risky command ({m.group(0).strip()})"
    return None


class ToolRunner:
    def __init__(self, mode: str = DEFAULT_MODE):
        self.mode = mode
        self.always: set[str] = set()

    def decide(self, name: str, risk: str | None) -> bool | None:
        """True = run without asking, False = refuse, None = ask the user."""
        if self.mode == "bypass":
            return True
        if self.mode == "plan":
            return False
        if name in self.always and not risk:
            return True
        if self.mode == "auto" and not risk:
            return True
        if self.mode == "accept-edits" and name != "run_bash" and not risk:
            return True
        return None

    def confirm(self, name: str, summary: str, risk: str | None = None) -> bool:
        verdict = self.decide(name, risk)
        if verdict is not None:
            if verdict and self.mode == "auto":
                eprint(dim(f"    (auto mode: allowed {name})"))
            return verdict
        if not sys.stdin.isatty():
            eprint(yellow(f"  refused {name}{' - ' + risk if risk else ''} "
                          f"(non-interactive, mode {self.mode}; use --mode bypass to allow)"))
            return False
        print(yellow(f"  Allow {name}?") + (red(f" [{risk}]") if risk else "") + " " + summary)
        try:
            ans = input(yellow("  [y]es / [n]o / [a]lways for this tool: ")).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if ans in ("a", "always"):
            self.always.add(name)
            return True
        return ans in ("y", "yes")

    def refusal(self, what: str) -> str:
        if self.mode == "plan":
            return (f"Not allowed: plan mode is read-only, so the {what} was not done. "
                    "Describe the plan and the exact changes instead; the user can switch modes to apply them.")
        return f"User denied the {what}."

    def run(self, name: str, a: dict) -> str:
        try:
            fn = getattr(self, "t_" + name, None)
            if fn is None:
                return f"Error: unknown tool {name}"
            out = fn(**a)
        except TypeError as ex:
            out = f"Error: bad arguments for {name}: {ex}"
        except Exception as ex:
            out = f"Error: {type(ex).__name__}: {ex}"
        if len(out) > MAX_TOOL_OUTPUT:
            out = out[:MAX_TOOL_OUTPUT] + f"\n... [truncated, {len(out)} chars total]"
        return out

    # -- read-only ---------------------------------------------------------- #
    def t_read_file(self, path, start_line=None, end_line=None):
        lines = read_text_file(path).splitlines()
        s = max(1, int(start_line or 1))
        e = min(len(lines), int(end_line or len(lines)))
        return "\n".join(f"{i:>6}\t{lines[i - 1]}" for i in range(s, e + 1)) or "(empty file)"

    def t_list_files(self, path=".", pattern=None, max_depth=4):
        root = Path(path).expanduser()
        out = []
        for dirpath, dirnames, filenames in os.walk(root):
            depth = len(Path(dirpath).relative_to(root).parts)
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            if depth >= int(max_depth):
                dirnames[:] = []
            for f in sorted(filenames):
                if pattern and not fnmatch.fnmatch(f, pattern):
                    continue
                out.append(str(Path(dirpath, f)))
                if len(out) >= 2000:
                    return "\n".join(out) + "\n... [stopped at 2000 entries]"
        return "\n".join(out) or "(no files)"

    def t_grep(self, pattern, path=".", glob=None):
        rx = re.compile(pattern)
        root = Path(path).expanduser()

        def walk():
            if root.is_file():
                yield root
                return
            for d, dn, fs in os.walk(root):
                dn[:] = [x for x in dn if x not in SKIP_DIRS]
                for f in fs:
                    yield Path(d, f)

        files = walk()
        hits = []
        for fp in files:
            if glob and not fnmatch.fnmatch(fp.name, glob):
                continue
            try:
                with open(fp, encoding="utf-8", errors="strict") as fh:
                    for n, line in enumerate(fh, 1):
                        if rx.search(line):
                            hits.append(f"{fp}:{n}:{line.rstrip()[:300]}")
                            if len(hits) >= 500:
                                return "\n".join(hits) + "\n... [stopped at 500 matches]"
            except (UnicodeDecodeError, OSError):
                continue
        return "\n".join(hits) or "(no matches)"

    # -- mutating ----------------------------------------------------------- #
    def t_write_file(self, path, content):
        p = Path(path).expanduser()
        verb = "overwrite" if p.exists() else "create"
        if not self.confirm("write_file", f"{verb} {path} ({len(content)} chars)", path_risk(path)):
            return self.refusal("write")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"Wrote {len(content)} chars to {path}"

    def t_edit_file(self, path, old_text, new_text):
        p = Path(path).expanduser()
        text = p.read_text(encoding="utf-8")
        n = text.count(old_text)
        if n != 1:
            return f"Error: old_text occurs {n} times in {path}; it must occur exactly once."
        preview = "\n".join(red("    - " + l) for l in old_text.splitlines()[:8]) + "\n" + \
                  "\n".join(green("    + " + l) for l in new_text.splitlines()[:8])
        if not self.confirm("edit_file", f"{path}\n{preview}", path_risk(path)):
            return self.refusal("edit")
        p.write_text(text.replace(old_text, new_text, 1), encoding="utf-8")
        return f"Edited {path}"

    def t_run_bash(self, command, timeout=120):
        if not self.confirm("run_bash", bold(command), command_risk(command)):
            return self.refusal("shell command")
        try:
            r = subprocess.run(command, shell=True, capture_output=True, text=True,
                               timeout=int(timeout), errors="replace")
        except subprocess.TimeoutExpired:
            return f"Error: command timed out after {timeout}s"
        out = r.stdout + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        return f"[exit {r.returncode}]\n{out}".rstrip()


# --------------------------------------------------------------------------- #
# Chat client
# --------------------------------------------------------------------------- #
class Chat:
    def __init__(self, args):
        self.args = args
        self.url = args.url.rstrip("/") + "/v1/chat/completions"
        self.system = args.system or SYSTEM_PROMPT.format(cwd=os.getcwd(), date=time.strftime("%Y-%m-%d"))
        if args.system_file:
            self.system = read_text_file(args.system_file)
        self.messages: list[dict] = [{"role": "system", "content": self.system}]
        self.reasoning = args.reasoning
        self.show_thinking = args.show_thinking
        self.tools_on = not args.no_tools
        self.tools = ToolRunner("bypass" if args.yes else args.mode)
        self.pending_files: list[str] = []
        self.usage = {"prompt": 0, "completion": 0, "requests": 0}
        self.last_prompt_tokens = 0

    # -- message building ---------------------------------------------------- #
    def attach(self, path: str) -> bool:
        try:
            block = file_block(path)
        except Exception as ex:
            eprint(red(f"  cannot attach {path}: {ex}"))
            return False
        self.pending_files.append(block)
        eprint(dim(f"  attached {path} ({len(block)} chars) - sent with your next message"))
        return True

    def build_user(self, text: str) -> str:
        text, mentioned = expand_mentions(text)
        if mentioned:
            eprint(dim("  inlined " + ", ".join(mentioned)))
        if self.pending_files:
            text = "\n\n".join(self.pending_files) + "\n\n" + text
            self.pending_files = []
        return text

    # -- HTTP ---------------------------------------------------------------- #
    def _request(self):
        body = {
            "model": "gpt-oss-120b",
            "messages": self.messages,
            "stream": True,
            "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"reasoning_effort": self.reasoning},
        }
        if self.args.max_tokens:
            body["max_tokens"] = self.args.max_tokens
        if self.args.temperature is not None:
            body["temperature"] = self.args.temperature
        if self.tools_on:
            if self.tools.mode == "plan":
                body["tools"] = [t for t in TOOLS if t["function"]["name"] not in MUTATING]
                body["messages"] = self.messages[:1] + [{"role": "system", "content":
                    "PLAN MODE: you may only read and search files. Do not try to change anything. "
                    "Investigate, then answer with a concrete step-by-step plan."}] + self.messages[1:]
            else:
                body["tools"] = TOOLS
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        return urllib.request.urlopen(req, timeout=self.args.request_timeout)

    def _stream_once(self, out) -> dict:
        """Run one completion; stream text to `out`. Return the assistant message."""
        content, reasoning = [], []
        calls: dict[int, dict] = {}
        thinking_open = False
        t0, n_tok = time.time(), 0
        with self._request() as resp:
            for raw in resp:
                line = raw.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                ev = json.loads(data)
                if ev.get("error"):
                    raise RuntimeError(ev["error"])
                if ev.get("usage"):
                    u = ev["usage"]
                    self.usage["prompt"] += u.get("prompt_tokens", 0)
                    self.usage["completion"] += u.get("completion_tokens", 0)
                    self.last_prompt_tokens = u.get("prompt_tokens", 0) + u.get("completion_tokens", 0)
                for ch in ev.get("choices") or []:
                    d = ch.get("delta") or {}
                    r = d.get("reasoning_content")
                    if r:
                        reasoning.append(r)
                        n_tok += 1
                        if self.show_thinking:
                            if not thinking_open:
                                out.write(dim("thinking: "))
                                thinking_open = True
                            out.write(dim(r))
                            out.flush()
                    c = d.get("content")
                    if c:
                        if thinking_open:
                            out.write("\n\n")
                            thinking_open = False
                        content.append(c)
                        n_tok += 1
                        out.write(c)
                        out.flush()
                    for tc in d.get("tool_calls") or []:
                        slot = calls.setdefault(tc.get("index", 0),
                                                {"id": "", "type": "function",
                                                 "function": {"name": "", "arguments": ""}})
                        if tc.get("id"):
                            slot["id"] = tc["id"]
                        f = tc.get("function") or {}
                        slot["function"]["name"] += f.get("name") or ""
                        slot["function"]["arguments"] += f.get("arguments") or ""
        self.usage["requests"] += 1
        if thinking_open:
            out.write("\n")
        if content and not "".join(content).endswith("\n"):
            out.write("\n")
        if not self.args.print_mode and not self.args.quiet:
            dt = max(time.time() - t0, 1e-6)
            eprint(dim(f"  [{n_tok} tok, {dt:.1f}s, {n_tok / dt:.1f} tok/s, ctx {self.last_prompt_tokens}]"))
        msg = {"role": "assistant", "content": "".join(content)}
        if reasoning:
            msg["reasoning_content"] = "".join(reasoning)
        if calls:
            msg["tool_calls"] = [calls[i] for i in sorted(calls)]
            for i, tc in enumerate(msg["tool_calls"]):
                tc["id"] = tc["id"] or f"call_{self.usage['requests']}_{i}"
        return msg

    def send(self, text: str, out=sys.stdout) -> str:
        """Send a user turn, run the tool loop, return the final answer text."""
        mark = len(self.messages)
        self.messages.append({"role": "user", "content": self.build_user(text)})
        try:
            for _ in range(self.args.max_steps):
                msg = self._stream_once(out)
                self.messages.append(msg)
                if not msg.get("tool_calls"):
                    return msg["content"]
                for tc in msg["tool_calls"]:
                    name = tc["function"]["name"]
                    try:
                        a = json.loads(tc["function"]["arguments"] or "{}")
                        bad = not isinstance(a, dict)
                    except json.JSONDecodeError:
                        a, bad = {}, True
                    shown = ", ".join(f"{k}={str(v)[:60]!r}" for k, v in a.items() if k != "content")
                    eprint(cyan(f"  ⏺ {name}({shown})"))
                    result = self.tools.run(name, a) if not bad else \
                        f"Error: could not parse arguments: {tc['function']['arguments'][:200]}"
                    first = result.splitlines()[0] if result else ""
                    eprint(dim(f"    ⎿ {first[:100]}{' …' if len(result) > len(first) else ''}"))
                    self.messages.append({"role": "tool", "tool_call_id": tc["id"],
                                          "name": name, "content": result})
            eprint(yellow(f"  stopped after {self.args.max_steps} tool steps"))
            return ""
        except KeyboardInterrupt:
            out.write("\n")
            eprint(yellow("  ⏹ interrupted"))
            # drop an unanswered tool-call tail so the history stays valid
            while len(self.messages) > mark + 1 and self.messages[-1]["role"] != "assistant":
                self.messages.pop()
            if self.messages[-1]["role"] == "user":
                self.messages.pop()
            return ""
        except urllib.error.URLError as ex:
            del self.messages[mark:]
            eprint(red(f"  request failed: {ex}"))
            return ""
        except Exception as ex:
            del self.messages[mark:]
            eprint(red(f"  error: {ex}"))
            return ""

    # -- session persistence ------------------------------------------------- #
    def save(self, path: str | None) -> str:
        if not path:
            SESSION_DIR.mkdir(parents=True, exist_ok=True)
            path = str(SESSION_DIR / time.strftime("session-%Y%m%d-%H%M%S.json"))
        p = Path(path).expanduser()
        if p.suffix.lower() == ".md":
            parts = []
            for m in self.messages[1:]:
                if m["role"] == "user":
                    parts.append(f"## User\n\n{m['content']}")
                elif m["role"] == "assistant" and m.get("content"):
                    parts.append(f"## Assistant\n\n{m['content']}")
            p.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
        else:
            p.write_text(json.dumps(self.messages, indent=2), encoding="utf-8")
        return str(p)

    def load(self, path: str):
        msgs = json.loads(Path(path).expanduser().read_text())
        if not isinstance(msgs, list) or not msgs or msgs[0].get("role") != "system":
            raise ValueError("not a saved session file")
        self.messages = msgs


# --------------------------------------------------------------------------- #
# REPL
# --------------------------------------------------------------------------- #
HELP = """\
Commands
  /help                  show this help
  /exit, /quit           leave (Ctrl+D also works)
  /clear                 start a new conversation
  /file PATH [PATH...]   attach file(s) (globs ok) to your next message
  /load PATH             send the contents of a file as your prompt
  /system [TEXT|@PATH]   show or replace the system prompt (clears history)
  /reasoning low|medium|high   set gpt-oss reasoning effort
  /think                 toggle showing the model's reasoning
  /tools on|off          enable or disable agent tools
  /mode [NAME|next]      show or set the permission mode (Shift+Tab cycles):
                           auto (default), ask, accept-edits, plan, bypass
  /yes                   shortcut for /mode bypass (again to return to auto)
  /save [PATH]           save the conversation (.json, or .md for a transcript)
  /resume PATH           load a saved .json conversation
  /undo                  remove the last exchange
  /stats                 token usage
  !COMMAND               run a shell command yourself (output not sent)

Input
  Enter sends. End a line with \\ to continue on the next line.
  Type \"\"\" on its own line to start and end a multi-line block.
  @path/to/file inside a message inlines that file.
  Ctrl+C stops a reply in progress; Ctrl+C at the prompt clears the line.
"""


def read_input(prompt: str) -> str:
    line = input(prompt)
    if line.strip() == '"""':
        lines = []
        while True:
            nxt = input(dim("… "))
            if nxt.strip() == '"""':
                break
            lines.append(nxt)
        return "\n".join(lines)
    lines = [line]
    while lines[-1].endswith("\\"):
        lines[-1] = lines[-1][:-1]
        lines.append(input(dim("… ")))
    return "\n".join(lines)


def set_mode(chat: Chat, name: str):
    tr = chat.tools
    if not name:
        for m in MODE_ORDER:
            mark = green("●") if m == tr.mode else " "
            print(f"  {mark} {m:<13}" + dim(MODES[m]))
        return
    if name == "next":
        name = MODE_ORDER[(MODE_ORDER.index(tr.mode) + 1) % len(MODE_ORDER)]
    if name not in MODES:
        print(red(f"  unknown mode {name}; choose from {', '.join(MODE_ORDER)}"))
        return
    tr.mode = name
    tr.always.clear()
    print(mode_label(name) + dim(f"  {MODES[name]}"))


def mode_label(mode: str) -> str:
    color = {"auto": green, "plan": cyan, "bypass": red}.get(mode, yellow)
    return color(f"  ⏵⏵ {mode} mode")


def handle_command(chat: Chat, line: str) -> bool:
    """Run a slash command. Return False to exit."""
    cmd, _, rest = line[1:].partition(" ")
    cmd, rest = cmd.lower(), rest.strip()
    if cmd in ("exit", "quit", "q"):
        return False
    if cmd in ("help", "h", "?"):
        print(HELP)
    elif cmd == "clear":
        chat.messages = chat.messages[:1]
        chat.pending_files = []
        print(dim("  conversation cleared"))
    elif cmd == "file":
        if not rest:
            print(red("  usage: /file PATH [PATH...]"))
        for pat in rest.split():
            matches = sorted(glob.glob(os.path.expanduser(pat))) or [pat]
            for m in matches:
                if Path(m).is_file():
                    chat.attach(m)
                else:
                    print(red(f"  not a file: {m}"))
    elif cmd == "load":
        try:
            text = read_text_file(rest)
        except Exception as ex:
            print(red(f"  cannot read {rest}: {ex}"))
            return True
        print(dim(f"  sending {rest} ({len(text)} chars)"))
        chat.send(text)
    elif cmd == "system":
        if not rest:
            print(chat.messages[0]["content"])
        else:
            text = read_text_file(rest[1:]) if rest.startswith("@") else rest
            chat.system = text
            chat.messages = [{"role": "system", "content": text}]
            print(dim("  system prompt set; conversation cleared"))
    elif cmd == "reasoning":
        if rest in ("low", "medium", "high"):
            chat.reasoning = rest
        print(dim(f"  reasoning effort: {chat.reasoning}"))
    elif cmd == "think":
        chat.show_thinking = not chat.show_thinking
        print(dim(f"  show thinking: {'on' if chat.show_thinking else 'off'}"))
    elif cmd == "tools":
        if rest in ("on", "off"):
            chat.tools_on = rest == "on"
        print(dim(f"  tools: {'on' if chat.tools_on else 'off'}"))
    elif cmd == "mode":
        set_mode(chat, rest)
    elif cmd == "yes":
        set_mode(chat, "auto" if chat.tools.mode == "bypass" else "bypass")
    elif cmd == "save":
        print(dim(f"  saved to {chat.save(rest or None)}"))
    elif cmd == "resume":
        try:
            chat.load(rest)
            n = sum(1 for m in chat.messages if m["role"] == "user")
            print(dim(f"  resumed {rest} ({n} user turns)"))
        except Exception as ex:
            print(red(f"  cannot resume: {ex}"))
    elif cmd == "undo":
        idx = max((i for i, m in enumerate(chat.messages) if m["role"] == "user"), default=None)
        if idx is None:
            print(dim("  nothing to undo"))
        else:
            del chat.messages[idx:]
            print(dim("  removed last exchange"))
    elif cmd == "stats":
        u = chat.usage
        print(dim(f"  requests {u['requests']}, prompt tokens {u['prompt']}, "
                  f"completion tokens {u['completion']}, current context {chat.last_prompt_tokens}, "
                  f"messages {len(chat.messages)}"))
    else:
        print(red(f"  unknown command /{cmd}; try /help"))
    return True


def repl(chat: Chat):
    if readline is not None:
        try:
            readline.read_history_file(HISTORY_FILE)
        except (FileNotFoundError, OSError):
            pass
        readline.set_history_length(2000)
        if "libedit" not in (readline.__doc__ or ""):
            # Shift+Tab: replace the line with "/mode next" and submit it
            readline.parse_and_bind(r'"\e[Z": "\C-a\C-k/mode next\n"')

    print(bold("gpt-oss-120b") + dim(f" · llama.cpp · {chat.args.url} · reasoning {chat.reasoning}"
                                     f" · tools {'on' if chat.tools_on else 'off'}"))
    print(mode_label(chat.tools.mode) + dim("  (Shift+Tab or /mode to switch)"))
    print(dim(f"  cwd: {os.getcwd()}   /help for commands, /exit to quit"))
    try:
        while True:
            try:
                line = read_input(cyan("> ") if not _COLOR else "\001\033[36m\002> \001\033[0m\002")
            except KeyboardInterrupt:
                print()
                continue
            except EOFError:
                print()
                break
            if not line.strip():
                continue
            s = line.strip()
            if s.startswith("/") and not s.startswith("//"):
                if not handle_command(chat, s):
                    break
                continue
            if s.startswith("!"):
                subprocess.run(s[1:], shell=True)
                continue
            print()
            chat.send(line)
            print()
    finally:
        if readline is not None:
            try:
                readline.write_history_file(HISTORY_FILE)
            except OSError:
                pass


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        prog="start_llama.py",
        description="Claude-CLI-style terminal for gpt-oss-120b on a local llama.cpp server.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="examples:\n"
               "  ./start_llama.py                          interactive session\n"
               "  ./start_llama.py -f spec.md               attach a file, then chat\n"
               "  ./start_llama.py -p 'summarize' < log.txt one-shot, piped input\n"
               "  ./start_llama.py -p @task.md -o out.md    prompt from file, answer to file\n"
               "  ./start_llama.py --prompt-file task.md    send a file, stay interactive\n")
    ap.add_argument("prompt", nargs="*", help="initial prompt (stays interactive unless -p)")
    ap.add_argument("-p", "--print", dest="print_mode", action="store_true",
                    help="non-interactive: answer the prompt and exit (prompt may be @file)")
    ap.add_argument("-f", "--file", action="append", default=[], metavar="PATH",
                    help="attach a file as context (repeatable, globs ok)")
    ap.add_argument("--prompt-file", metavar="PATH", help="read the first prompt from a file")
    ap.add_argument("-o", "--output", metavar="PATH", help="with -p, also write the answer to this file")
    ap.add_argument("--system", help="replace the system prompt")
    ap.add_argument("--system-file", metavar="PATH", help="read the system prompt from a file")
    ap.add_argument("-r", "--reasoning", choices=["low", "medium", "high"], default="medium",
                    help="gpt-oss reasoning effort (default: medium)")
    ap.add_argument("--show-thinking", action="store_true", help="print the model's reasoning")
    ap.add_argument("--no-tools", action="store_true", help="disable agent tools")
    ap.add_argument("--mode", choices=MODE_ORDER, default=DEFAULT_MODE if DEFAULT_MODE in MODES else "auto",
                    help="permission mode: auto (default; asks only for risky actions), ask, "
                         "accept-edits, plan (read-only), bypass (never ask)")
    ap.add_argument("-y", "--yes", action="store_true", help="never ask before writes or shell commands (same as --mode bypass)")
    ap.add_argument("--max-steps", type=int, default=25, help="max tool-call rounds per message")
    ap.add_argument("--max-tokens", type=int, help="max tokens per reply")
    ap.add_argument("--temperature", type=float, help="override sampling temperature")
    ap.add_argument("--resume", metavar="PATH", help="resume a saved .json session")
    ap.add_argument("--url", default=DEFAULT_URL, help=f"llama-server URL (default: {DEFAULT_URL})")
    ap.add_argument("-m", "--model", help="GGUF path (default: first *.gguf in ~/models/gpt-oss-120b)")
    ap.add_argument("--server-bin", default=DEFAULT_SERVER, help="llama-server binary")
    ap.add_argument("--server-arg", action="append", default=[], metavar="ARG",
                    help="extra argument for llama-server (repeatable, e.g. --server-arg=-c --server-arg=65536)")
    ap.add_argument("--no-start", action="store_true", help="never start llama-server; require one running")
    ap.add_argument("--keep-server", action="store_true", help="leave a server we started running on exit")
    ap.add_argument("--startup-timeout", type=int, default=900, help="seconds to wait for model load")
    ap.add_argument("--request-timeout", type=int, default=3600, help="seconds per request")
    ap.add_argument("-q", "--quiet", action="store_true", help="less status output")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)

    prompt = " ".join(args.prompt).strip()
    if prompt.startswith("@") and Path(prompt[1:]).expanduser().is_file():
        prompt = read_text_file(prompt[1:])
    if args.prompt_file:
        prompt = (prompt + "\n\n" if prompt else "") + read_text_file(args.prompt_file)

    piped = ""
    if not sys.stdin.isatty():
        piped = sys.stdin.read()
        if not args.print_mode:
            args.print_mode = True  # stdin is consumed; cannot be interactive
    if args.print_mode:
        args.quiet = True
        if not prompt and not piped.strip():
            eprint(red("Error: -p needs a prompt (argument, @file, --prompt-file or stdin)."))
            return 2

    server = start_server(args)
    try:
        chat = Chat(args)
        if args.resume:
            chat.load(args.resume)
        for pat in args.file:
            for m in sorted(glob.glob(os.path.expanduser(pat))) or [pat]:
                if not chat.attach(m) and args.print_mode:
                    return 1

        if args.print_mode:
            text = prompt
            if piped.strip():
                text = (text + "\n\n" if text else "") + f"<stdin>\n{piped}\n</stdin>"
            answer = chat.send(text)
            if args.output:
                Path(args.output).write_text(answer, encoding="utf-8")
            return 0 if answer else 1

        if prompt:
            print(cyan("> ") + (prompt if len(prompt) < 300 else prompt[:300] + dim(" …")))
            print()
            chat.send(prompt)
            print()
        repl(chat)
        return 0
    finally:
        if server is not None and not args.keep_server:
            if not args.quiet:
                eprint(dim("Stopping llama-server..."))
            stop_server(server)


if __name__ == "__main__":
    sys.exit(main())
