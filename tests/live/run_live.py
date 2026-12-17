"""Live token test: the same series of sessions with and without Token Saver.

Each condition gets its own fresh copy of an example game. Every prompt runs
as a separate, non-interactive Claude Code session (claude -p), one after
another, so later sessions can benefit from what earlier ones recorded.
Only the MCP config (and the one-line pointer that the personal CLAUDE.md
would normally hold) differs between the two conditions.

Usage:
    python tests/live/run_live.py --game dungeon --model sonnet --workdir <scratch folder>

Results are written to tests/live/results/ as JSON and markdown. Series with a
"source" (a real project outside this repository) go to results/private/, which
git ignores, because results quote the project's code.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
VENV_PYTHON = REPO / ".venv" / "Scripts" / "python.exe"
if not VENV_PYTHON.exists():
    VENV_PYTHON = REPO / ".venv" / "bin" / "python"

POINTER = (
    "If Token Saver context appears at session start, use its facts directly, look things "
    "up with its find command before searching, and save lasting discoveries with its commands."
)

SERIES = {
    "dungeon": {
        "prompts": [
            "How do I run this game and its tests? Reply in two or three short lines.",
            "Add a 'rest' command that restores 3 HP, up to a maximum of 10, with a test. "
            "Make sure all tests pass.",
            "Run the test suite and report the result in one line.",
        ],
        "check": {"env": {"DUNGEON_DATA_DIR": "data"}, "cmd": [sys.executable, "-m", "pytest", "-q"]},
    },
    "arena": {
        "prompts": [
            "Add a 'shield' item that blocks all damage from the next hit the player takes, "
            "with a test. Make sure all tests pass.",
            "Package the game for release and tell me where the output file is.",
            "Add a 'potion' item that heals 5 HP, with a test. Make sure all tests pass.",
        ],
        "check": {"env": {}, "cmd": [sys.executable, "-m", "pytest", "-q"]},
    },
    "wftf": {
        # A real project, copied without sounds, binaries and data files.
        "source": r"C:\Users\ATRC\OneDrive\projects\AI generated projects\war from the future",
        "game": "war from the future",
        "ignore": ["*.ogg", "*.wav", "*.mp3", "*.exe", "*.dll", "*.dat", "*.zip", ".git",
                   ".claude", "sounds", "potential_sound_directory", "recovered", "recovered_raw",
                   "logs", "fmedia"],
        "prompts": [
            "How is the vehicle system implemented? Name the main files and briefly explain how "
            "vehicles move and take damage.",
            "How do I compile and run the client and the server? Answer briefly.",
            "Where does the server handle a player buying something from a store? Name the file "
            "and function.",
            "Make the server log a line whenever a player buys something from a store, with the "
            "player name and the item. Keep the change small.",
            "How does a raid start and end? Answer briefly, naming the files and functions involved.",
            "Make vehicles take 10 percent less damage. Keep the change small.",
        ],
        "check": None,
    },
    "bat": {
        # Blind Arena Tournament: a real Node.js game with its own CLAUDE.md.
        "source": r"C:\Users\ATRC\OneDrive\projects\AI generated projects\Blind Arena Tournament",
        "game": "Blind Arena Tournament",
        "ignore": ["*.mp3", "*.ogg", "*.wav", "*.png", "*.jpg", "*.pak", "*.exe", "*.dll", "*.zip",
                   "*.jsonl", "*.log", ".git", ".claude", "node_modules", "original", "film",
                   "trailer", "voice_test", "logs"],
        "prompts": [
            "How does matchmaking work: how do players get put into a match? Name the main "
            "files and functions briefly.",
            "How do I run the checks and deploy this game? Answer briefly.",
            "Where is weapon damage calculated? Name the file and function.",
            "Make the server log a line whenever a player joins a match, with the player name "
            "and the match mode. Keep the change small.",
            "How does the party system work? Answer briefly, naming the files and functions involved.",
            "Make the party size limit 5 instead of 4. Keep the change small.",
        ],
        "check": None,
    },
    "bat-revisit": {
        # Blind Arena Tournament again, but later sessions come back to the topics
        # earlier ones learned, the way work on one game goes over a week.
        "source": r"C:\Users\ATRC\OneDrive\projects\AI generated projects\Blind Arena Tournament",
        "game": "Blind Arena Tournament",
        "ignore": ["*.mp3", "*.ogg", "*.wav", "*.png", "*.jpg", "*.pak", "*.exe", "*.dll", "*.zip",
                   "*.jsonl", "*.log", ".git", ".claude", "node_modules", "original", "film",
                   "trailer", "voice_test", "logs"],
        "prompts": [
            "How does matchmaking work: how do players get put into a match? Name the main "
            "files and functions briefly.",
            "How is weapon damage calculated when a bullet hits a player? Name the file and "
            "function and the order of adjustments, briefly.",
            "Make the server log a line whenever a player joins a match, with the player name "
            "and the match mode. Keep the change small.",
            "Make explosions deal 20 percent less damage. Keep the change small.",
            "How does a party get into a match together? Answer briefly, naming the files and "
            "functions involved.",
            "Make the party size limit 5 instead of 4. Keep the change small.",
            "Where is armor applied when a player is hit? Name the file and function.",
            "How does a League match pick its players? Name the file and function briefly.",
        ],
        "check": None,
    },
    "order-up": {
        # Order Up: a real NVGT audio game, about 8,700 lines, with its docs in a docs
        # folder and no CLAUDE.md. Later sessions come back to topics earlier ones learned.
        # No check: its full logic test takes over seven minutes. Set ORDER_UP_DIR to
        # the game's folder to run it.
        "source": os.environ.get("ORDER_UP_DIR", ""),
        "game": "order_up",
        "ignore": ["*.exe", "*.dll", "*.zip", "*.ogg", "*.wav", "*.mp3", "*.log", ".git", ".claude",
                   "sounds", "voices", "release", "tmp_dump"],
        "prompts": [
            "How does serving a customer work: what happens when Enter is pressed, and how are "
            "payment and tips worked out? Name the main files and functions briefly.",
            "How do I compile the game and run its tests? Answer briefly.",
            "Make customers wait 10 percent longer before walking out, in every shift. "
            "Keep the change small.",
            "How is a combo detected and how much does it pay? Name the file and function.",
            "How does the weather change what customers order? Answer briefly, naming the "
            "files and functions involved.",
            "Make the combo bonus pay 2 more coins. Keep the change small.",
            "How does endless mode decide the game is over? Name the file and function.",
            "Where are tips calculated? Name the file and function.",
        ],
        "check": None,
    },
    "super-nvgt": {
        # A private fork of the NVGT engine: C++ with AngelScript includes, about 2,000
        # docs pages, and a long CLAUDE.md. No check: a full build and test run is too slow.
        # Set SUPER_NVGT_DIR to its folder to run it.
        "source": os.environ.get("SUPER_NVGT_DIR", ""),
        "game": "super-nvgt",
        "ignore": [".git", "user", "windev", "*.exe", "*.dll", "*.lib", "*.obj", "*.pdb", "*.ogg",
                   "*.zip", "obj", "libs", ".sconf_temp", ".sconsign.dblite"],
        "prompts": [
            "How does sound_pool position its sounds relative to the listener, and how does it "
            "clean up finished sounds? Name the main files and functions briefly.",
            "How do I build this project and run its tests? Answer briefly.",
            "How does the compile command turn a script into a standalone executable? Name the "
            "main C++ files and functions briefly.",
            "In the menu include, when first letter navigation finds no item starting with the "
            "pressed letter, play the edge sound. Keep the change small.",
            "Where does sound_pool update the position of its sounds when the listener moves? "
            "Name the file and function.",
            "How does a pack file get opened and read, and how does sound.load find a file "
            "inside one? Name the files and functions briefly.",
            "Where does the bundler decide which libraries to copy next to the compiled game? "
            "Name the file and function.",
            "How does the menu include handle first letter navigation? Name the file and function.",
        ],
        "check": None,
    },
    "arena-long": {
        "game": "arena",
        "prompts": [
            "Add a 'shield' item that blocks all damage from the next hit the player takes, "
            "with a test. Make sure all tests pass.",
            "How does the combat system work? Answer briefly and name the files involved.",
            "Package the game for release and tell me where the output file is.",
            "Add a 'potion' item that heals 5 HP, with a test. Make sure all tests pass.",
            "Add a 'dragon' monster with 30 HP and attack 8, with a test that a player can "
            "fight it. Make sure all tests pass.",
            "Where is damage calculated during a fight, and how is it randomized? Answer briefly.",
        ],
        "check": {"env": {}, "cmd": [sys.executable, "-m", "pytest", "-q"]},
    },
}

# The with condition uses the session start hook and the command line tool.
# Set True to also load the MCP server.
WITH_MCP = False

BASE_TOOLS = ["Bash", "Read", "Edit", "Write", "Glob", "Grep"]


def sh(cmd: list[str], cwd: Path, env: dict | None = None, timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def clean_env() -> dict:
    env = dict(os.environ)
    for name in ("TOKEN_SAVER_ROOT", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "DUNGEON_DATA_DIR"):
        env.pop(name, None)
    return env


def prepare(game: str, dest: Path, source: str | None = None, ignore: list[str] | None = None) -> Path:
    project = dest / game
    try:
        shutil.copytree(Path(source) if source else HERE / "games" / game, project,
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".token_saver",
                                                      "local.toml", "_assets.py", "dist", *(ignore or [])))
    except shutil.Error as e:
        if os.name == "nt" and any("WinError 206" in str(x) or "WinError 3" in str(x) for x in e.args[0]):
            sys.exit("Copying the project failed because some paths are too long for Windows. "
                     "Use a short --workdir, such as C:\\tslive.")
        raise
    sh(["git", "init", "-q", "-b", "main"], project)
    sh(["git", "add", "-A"], project)
    sh(["git", "-c", "user.name=live-test", "-c", "user.email=live-test@example.invalid",
        "commit", "-q", "-m", "initial"], project)
    return project


def hook_settings(path: Path) -> Path:
    command = f'"{VENV_PYTHON}" -m token_saver.hook'
    path.write_text(json.dumps({"hooks": {"SessionStart": [
        {"hooks": [{"type": "command", "command": command}]}]}}, indent=2))
    return path


def mcp_config(path: Path, project: Path, enabled: bool) -> Path:
    servers = {}
    if enabled and WITH_MCP:
        servers["token-saver"] = {
            "command": str(VENV_PYTHON),
            "args": ["-m", "token_saver.server"],
            "env": {"TOKEN_SAVER_ROOT": str(project)},
        }
    path.write_text(json.dumps({"mcpServers": servers}, indent=2))
    return path


def run_session(claude: str, prompt: str, project: Path, config: Path, settings: Path | None,
                model: str, budget: float, timeout: int = 900) -> dict:
    enabled = settings is not None
    tools = BASE_TOOLS + (["mcp__token-saver"] if enabled else [])
    cmd = [claude, "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", model,
           "--mcp-config", str(config), "--strict-mcp-config",
           # Leave out the user's own settings: they may install the Token Saver
           # hook for every project, which would switch it on in both conditions.
           "--setting-sources", "project,local",
           "--allowedTools", ",".join(tools), "--permission-mode", "acceptEdits",
           "--no-session-persistence", "--max-budget-usd", str(budget)]
    if enabled:
        cmd += ["--append-system-prompt", POINTER, "--settings", str(settings)]
    started = time.time()
    try:
        stdout = sh(cmd, project, env=clean_env(), timeout=timeout).stdout
        stderr = ""
    except subprocess.TimeoutExpired as e:
        # Record the session as failed instead of losing the whole series.
        stdout = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        stderr = f"session timed out after {timeout} seconds"
    data: dict = {}
    tools_used: list[str] = []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    tools_used.append(block.get("name", "?"))
        elif event.get("type") == "result":
            data = event
    if not data:
        data = {"is_error": True, "result": (stdout + stderr)[-2000:]}
    usage = data.get("usage") or {}
    return {
        "prompt": prompt,
        "seconds": round(time.time() - started, 1),
        "is_error": data.get("is_error"),
        "turns": data.get("num_turns"),
        "cost_usd": data.get("total_cost_usd"),
        "input_tokens": usage.get("input_tokens", 0),
        "cache_creation_tokens": usage.get("cache_creation_input_tokens", 0),
        "cache_read_tokens": usage.get("cache_read_input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "tools": tools_used,
        "answer": (data.get("result") or "")[:600],
    }


def check(project: Path, spec: dict | None) -> bool | str:
    if spec is None:
        return "not checked"
    env = {**clean_env(), **spec["env"]}
    try:
        return sh(spec["cmd"], project, env=env, timeout=300).returncode == 0
    except subprocess.TimeoutExpired:
        return "timed out"


def dump_facts(project: Path) -> list[str]:
    db = project / ".token_saver" / "knowledge.db"
    if not db.exists():
        return []
    conn = sqlite3.connect(db)
    systems = conn.execute(
        "SELECT name, summary FROM entities WHERE kind = 'system' ORDER BY id").fetchall()
    rows = conn.execute(
        "SELECT e.name, f.category, f.key, f.value, f.source FROM facts f"
        " JOIN entities e ON e.id = f.entity_id ORDER BY f.id").fetchall()
    conn.close()
    files: dict[str, list[str]] = {}
    for e, c, k, v, _ in rows:
        if c == "location" and k == v and e != "project":
            files.setdefault(e, []).append(v)
    out = [f"system {n}: {s} Files: {', '.join(files.get(n, [])) or 'none'}." for n, s in systems]
    out += [f"{'' if e == 'project' else e + ' '}{c}.{k}: {v} ({s})" for e, c, k, v, s in rows
            if not (c == "location" and k == v and e != "project")]
    return out


def total(s: dict) -> int:
    return s["input_tokens"] + s["cache_creation_tokens"] + s["cache_read_tokens"] + s["output_tokens"]


def redact(text: str) -> str:
    """Hide email and server login addresses, since results are committed."""
    return re.sub(r"[\w.+-]+@(?:[\w-]+\.)+[A-Za-z]{2,}\b", "USER@HOST", text)


def write_report(results: dict, out_dir: Path, stamp: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{stamp}.json").write_text(redact(json.dumps(results, indent=2)))
    lines = [f"# Live run {stamp}", "", f"Game: {results['game']}. Model: {results['model']}.", ""]
    for cond in ("without", "with"):
        ss = results[cond]["sessions"]
        lines.append(f"Total {cond}: {sum(total(s) for s in ss):,} tokens, "
                     f"{sum(s['turns'] or 0 for s in ss)} turns, "
                     f"{round(sum(s['cost_usd'] or 0 for s in ss), 3)} dollars."
                     + (f" {sum(1 for s in ss if s.get('is_error'))} sessions failed: totals not comparable."
                        if any(s.get("is_error") for s in ss) else ""))
    lines.append("")
    for cond in ("without", "with"):
        lines.append(f"## {cond} Token Saver")
        lines.append("")
        for i, s in enumerate(results[cond]["sessions"], 1):
            lines.append(
                f"{i}. Session {i}: {total(s):,} tokens in total "
                f"({s['cache_read_tokens']:,} cache reads, {s['cache_creation_tokens']:,} cache writes, "
                f"{s['input_tokens']:,} plain input, {s['output_tokens']:,} output), "
                f"{s['turns']} turns, {s['cost_usd']} dollars, {s['seconds']} seconds, "
                f"tests pass afterwards: {s['tests_pass']}. "
                f"Tools: {', '.join(s.get('tools', [])) or 'none'}."
                + (f" FAILED: {s['answer'][:200]}" if s.get("is_error") else "")
            )
        lines.append("")
    if results["with"]["facts"]:
        lines.append("## Facts recorded by the with run")
        lines.append("")
        lines.extend(f"- {f}" for f in results["with"]["facts"])
        lines.append("")
    report = out_dir / f"{stamp}.md"
    report.write_text(redact("\n".join(lines)))
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default="dungeon", choices=sorted(SERIES))
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--workdir", required=True, help="Scratch folder for the project copies.")
    ap.add_argument("--budget", type=float, default=1.0, help="Dollar cap per session.")
    ap.add_argument("--repeats", type=int, default=1, help="Run the whole series this many times.")
    ap.add_argument("--timeout", type=int, default=900, help="Seconds before a session is stopped.")
    args = ap.parse_args()
    totals = {"without": [], "with": []}
    for i in range(args.repeats):
        results = run_series(args, i + 1)
        for cond in totals:
            totals[cond].append(sum(s["cost_usd"] or 0 for s in results[cond]["sessions"]))
    if args.repeats > 1:
        lines = [f"Repeats of {args.game}, {args.repeats} runs, dollars per series:"]
        for cond, costs in totals.items():
            lines.append(f"- {cond}: " + ", ".join(f"{c:.3f}" for c in costs)
                         + f"; mean {sum(costs) / len(costs):.3f}")
        print("\n".join(lines))
        out = HERE / "results" / f"{datetime.now():%Y%m%d-%H%M%S}-repeats.md"
        out.write_text("\n".join(lines) + "\n")


def run_series(args, repeat: int) -> dict:

    claude = shutil.which("claude")
    if not claude:
        sys.exit("claude command not found")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    work = Path(args.workdir) / f"live-{stamp}"
    series = SERIES[args.game]
    if "source" in series and not series["source"]:
        sys.exit(f"The {args.game} series needs its game folder: see the comment on it in SERIES")
    results = {"game": args.game, "model": args.model, "repeat": repeat}

    for cond in ("without", "with"):
        enabled = cond == "with"
        project = prepare(series.get("game", args.game), work / cond, series.get("source"), series.get("ignore"))
        config = mcp_config(work / f"{cond}-mcp.json", project, enabled)
        settings = hook_settings(work / "hook-settings.json") if enabled else None
        sessions = []
        for prompt in series["prompts"]:
            s = run_session(claude, prompt, project, config, settings, args.model, args.budget,
                            args.timeout)
            if not enabled and (project / ".token_saver").exists():
                sys.exit("Token Saver ran in the without condition: the comparison is not valid")
            s["tests_pass"] = check(project, series["check"])
            sessions.append(s)
            print(f"{cond}: {total(s):,} tokens, {s['turns']} turns, error={s['is_error']}", flush=True)
        results[cond] = {"project": str(project), "sessions": sessions, "facts": dump_facts(project)}

    report = write_report(
        results, HERE / "results" / ("private" if "source" in series else ""), stamp)
    print(f"report: {report}")
    return results


if __name__ == "__main__":
    main()
