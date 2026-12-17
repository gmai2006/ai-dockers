# start_llama.py — local gpt-oss-120b terminal

`start_llama.py` is an interactive command-line chat for **gpt-oss-120b** running on a local **llama.cpp** server, modeled on the Claude CLI. It replaces `start_gpt_cli.sh` and adds file input, one-shot mode, slash commands, saved sessions, and agent tools (the model can read, search and edit files and run shell commands, with your approval).

It uses only the Python standard library; there is nothing to install.

## Requirements

| Item | Default location | Override |
|---|---|---|
| Python | 3.10 or newer | — |
| `llama-server` | `/opt/llama.cpp/bin/llama-server`, then `PATH` | `--server-bin PATH` or `LLAMA_SERVER` env var |
| Model (GGUF) | first `*.gguf` in `/srv/models/gpt-oss-120b/` | `-m PATH` or `LLAMA_MODEL_DIR` env var |
| Server URL | `http://127.0.0.1:8080` | `--url URL` or `LLAMA_URL` env var |

The model needs about 65 GB of memory. Close any other session that has it loaded (for example `start_gpt_cli.sh` / `llama-cli`) before starting a new server.

## Quick start

```bash
./start_llama.py
```

On the first run the script:

1. Checks whether a `llama-server` is already answering at the URL. If so, it uses it.
2. Otherwise it sets the power profile to `performance` (if `powerprofilesctl` exists) and starts `llama-server` with the same settings as `start_gpt_cli.sh` (`-ngl 99 -c 131072 -fa on -ctk q8_0 -ctv q8_0 --temp 1.0 --top-p 1.0 --top-k 0 -b 2048 -ub 512 -t 10 --jinja`).
3. Waits for the model to load (up to 15 minutes; a counter is shown), then opens the prompt.

When you quit, a server the script started is stopped. Use `--keep-server` to leave it running so later runs start instantly:

```bash
./start_llama.py --keep-server     # first run: loads the model and keeps it loaded
./start_llama.py                   # later runs: reuse the running server
```

Server output is written to `~/.start_llama/llama-server.log`.

## Interactive use

```
gpt-oss-120b · llama.cpp · http://127.0.0.1:8080 · reasoning medium · tools on
  cwd: /path/to/project   /help for commands, /exit to quit
> explain what @src/config_loader.py does
```

### Typing input

| Action | How |
|---|---|
| Send | Enter |
| Continue on the next line | end the line with `\` |
| Multi-line block | type `"""` on its own line, paste or type, then `"""` again |
| Include a file | write `@path/to/file` anywhere in the message (`@"path with spaces.txt"` also works) |
| Stop a reply | Ctrl+C |
| Clear the current line | Ctrl+C at the prompt |
| Quit | `/exit` or Ctrl+D |
| Run a shell command yourself | `!ls -la` (the output is not sent to the model) |

Up/down arrows recall earlier input; history is kept in `~/.start_llama_history`.

After each reply a status line shows token count, speed and current context size, e.g. `[412 tok, 9.3s, 44.3 tok/s, ctx 5120]`.

### Slash commands

| Command | What it does |
|---|---|
| `/help` | list commands |
| `/exit`, `/quit` | leave |
| `/clear` | start a new conversation |
| `/file PATH [PATH...]` | attach file(s) to your next message; globs work (`/file src/*.py`) |
| `/load PATH` | send the contents of a file as your message |
| `/system` | show the system prompt |
| `/system TEXT` or `/system @file.md` | replace the system prompt (clears the conversation) |
| `/reasoning low\|medium\|high` | set gpt-oss reasoning effort |
| `/think` | toggle showing the model's reasoning |
| `/tools on\|off` | enable or disable agent tools |
| `/mode` | list permission modes and show the current one |
| `/mode NAME` | switch mode: `auto`, `ask`, `accept-edits`, `plan`, `bypass` (see [Permission modes](#permission-modes)) |
| `/mode next` or **Shift+Tab** | cycle to the next mode |
| `/yes` | switch between `bypass` and `auto` |
| `/save [PATH]` | save the conversation; `.json` can be resumed, `.md` is a readable transcript. Without a path it goes to `~/.start_llama/sessions/` |
| `/resume PATH` | load a saved `.json` conversation |
| `/undo` | remove the last exchange |
| `/stats` | token usage for this session |

## Input from files

| Goal | Command |
|---|---|
| Attach files, then chat | `./start_llama.py -f spec.md -f "src/*.py"` |
| Start with a prompt from a file, stay interactive | `./start_llama.py --prompt-file instructions/task.md` |
| Ask once with a prompt file, then exit | `./start_llama.py -p @instructions/task.md` |
| Pipe data in | `cat server.log \| ./start_llama.py -p "find the errors"` |
| Save the answer to a file | `./start_llama.py -p @task.md -o answer.md` |
| Prompt text plus a prompt file | `./start_llama.py --prompt-file task.md "focus on section 2"` |

Attached files are sent to the model as `<file path="...">…</file>` blocks; piped input as `<stdin>…</stdin>`. Each file is capped at 512 KB; binary files are refused.

## One-shot mode (`-p`)

`-p` / `--print` answers a single prompt and exits, printing only the answer to stdout (status messages go to stderr), so it works in scripts:

```bash
./start_llama.py -p "Write a haiku about migrations" > haiku.txt
./start_llama.py -p @review_prompt.md -f src/app.py -o review.md
```

Piping into the script always uses one-shot mode, because stdin is consumed by the pipe. The exit code is `0` when an answer was produced and `1` otherwise.

In one-shot mode nobody can answer a permission question, so anything that would ask is refused instead. In the default `auto` mode, ordinary edits inside the current folder and safe shell commands still run; risky ones are refused. Use `--mode bypass` (or `-y`) to allow everything, or `--mode plan` for a read-only answer.

## Agent tools

With tools on (the default), the model can call:

| Tool | Purpose |
|---|---|
| `read_file` | read a file, optionally a line range |
| `list_files` | list files under a directory, with optional glob |
| `grep` | regex search across files |
| `write_file` | create or overwrite a file |
| `edit_file` | replace one exact snippet in a file (shows a diff when asking) |
| `run_bash` | run a shell command in the current directory |

Reading and searching never ask. Whether writes, edits and shell commands ask first depends on the permission mode.

Each call is shown as it happens:

```
  ⏺ grep(pattern='EnsureCreated', path='test_data')
    ⎿ test_data/music_store/Startup.cs:88:    db.Database.EnsureCreated();
  ⏺ run_bash(command='rm -rf build')
  Allow run_bash? [risky command (rm -rf)] rm -rf build
  [y]es / [n]o / [a]lways for this tool:
```

Answering `a` approves that tool for the rest of the session (until you change mode). Risky actions still ask. Use `--no-tools` (or `/tools off`) for plain chat. A single message may use at most 25 tool rounds (`--max-steps`).

### Permission modes

The mode decides which actions run without asking. **The default is `auto`.**

| Mode | Writes and edits | Shell commands | Use it when |
|---|---|---|---|
| `auto` (default) | run without asking inside the current folder; **ask** outside it or for sensitive files | run without asking; **ask** for risky ones | everyday work |
| `ask` | always ask | always ask | you want to review every change |
| `accept-edits` | run without asking inside the current folder | always ask | the model is editing code and you want to check commands |
| `plan` | not allowed | not allowed | you want analysis or a plan with no changes; the model only gets read-only tools |
| `bypass` | never ask | never ask | throwaway folders or a git checkout you can restore |

Switch modes at any time:

- at startup: `--mode ask`, `--mode plan`, … (`-y` is the same as `--mode bypass`)
- by default for every run: `export START_LLAMA_MODE=ask`
- during a session: `/mode NAME`, `/mode next`, Shift+Tab (cycles auto → ask → accept-edits → plan → bypass), or `/yes` to toggle bypass

The current mode is shown under the banner (`⏵⏵ auto mode`) and each time it changes.

**What auto mode treats as risky** (it asks first, or refuses in `-p` mode):

- writes or edits outside the current folder, or to sensitive files and folders (`.git`, `.env*`, `.ssh`, `.gnupg`, `.aws`, `.netrc`, `.claude`)
- `rm -r` / `rm -f`, `find -delete` / `-exec`, `xargs rm`, `shred`, `dd`, `mkfs`, disk tools
- `sudo` / `su` / `doas`, `systemctl`, `shutdown` / `reboot`, `kill` / `pkill`
- recursive `chmod` / `chown`
- destructive git (`push`, `reset --hard`, `clean`, `rebase`, `branch -D`, `restore`, `stash drop`)
- network uploads and remote access (`curl`/`wget` piped to a shell or sending data, `ssh`, `scp`, `rsync`, `nc`)
- system package installs or removals (`apt`, `dnf`, `pacman`, `brew`, `npm -g`, `pip --user`)
- `docker rm` / `rmi` / `prune`, SQL `DROP` / `TRUNCATE`
- output redirected to an absolute path or the home folder, `eval` / `exec`, fork bombs

This is a pattern check, not a sandbox. It catches common mistakes but cannot judge every command, so use `ask` or `plan` mode when the stakes are high.

## All options

```
./start_llama.py [options] [prompt ...]
```

| Option | Meaning |
|---|---|
| `prompt` | first message; the session stays interactive unless `-p` is given. `@file` reads it from a file |
| `-p`, `--print` | answer and exit |
| `-f`, `--file PATH` | attach a file (repeatable, globs work) |
| `--prompt-file PATH` | read the first prompt from a file |
| `-o`, `--output PATH` | with `-p`, also write the answer to a file |
| `--system TEXT` | replace the system prompt |
| `--system-file PATH` | read the system prompt from a file |
| `-r`, `--reasoning low\|medium\|high` | reasoning effort (default `medium`) |
| `--show-thinking` | print the model's reasoning |
| `--no-tools` | disable agent tools |
| `--mode MODE` | permission mode: `auto` (default), `ask`, `accept-edits`, `plan`, `bypass` |
| `-y`, `--yes` | same as `--mode bypass` |
| `--max-steps N` | max tool rounds per message (default 25) |
| `--max-tokens N` | max tokens per reply |
| `--temperature T` | override the sampling temperature |
| `--resume PATH` | resume a saved `.json` session |
| `--url URL` | llama-server URL (default `http://127.0.0.1:8080`) |
| `-m`, `--model PATH` | GGUF model file |
| `--server-bin PATH` | llama-server binary |
| `--server-arg ARG` | extra llama-server argument, repeatable (e.g. `--server-arg=-c --server-arg=65536`) |
| `--no-start` | never start a server; fail if none is running |
| `--keep-server` | leave a server this script started running on exit |
| `--startup-timeout S` | seconds to wait for the model to load (default 900) |
| `--request-timeout S` | seconds allowed per request (default 3600) |
| `-q`, `--quiet` | fewer status messages |

Set `NO_COLOR=1` to turn off colors, and `START_LLAMA_MODE` to change the default permission mode.

## Examples

```bash
# Ask for a plan only, no changes
./start_llama.py --mode plan "How should we migrate test_data/music_store to ASP.NET Core 8?"

# Approve every action yourself
./start_llama.py --mode ask

# Review code with high reasoning, showing the model's thinking
./start_llama.py -r high --show-thinking -f "src/*.py" "Review these modules for bugs"

# Run one of the project instruction files as a task and keep the answer
./start_llama.py -p @instructions/instructions2.md -o instructions/llama_answer.md

# Use a server that is already running elsewhere, never start one
./start_llama.py --url http://127.0.0.1:9931 --no-start

# Smaller context to save memory
./start_llama.py --server-arg=-c --server-arg=32768

# Continue yesterday's session
./start_llama.py --resume ~/.start_llama/sessions/session-20261210-163000.json
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `llama-server exited during startup` | Read the last lines printed (also in `~/.start_llama/llama-server.log`). Usually out of memory: close other model sessions or reduce context with `--server-arg=-c --server-arg=32768`. |
| `did not become healthy within 900s` | Model loading is slow on first read from disk; raise `--startup-timeout`. |
| `no .gguf model in /srv/models/gpt-oss-120b` | Download the model, or pass `-m /path/to/model.gguf`. |
| `request failed: Connection refused` | The server stopped; restart the script. |
| Tool calls show up as plain text | The server must run with `--jinja` (the default here); update llama.cpp if the gpt-oss template is not recognized. |
| Port 8080 already used by another program | Use `--url http://127.0.0.1:8090`. |
