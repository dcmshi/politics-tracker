"""Run the whole project, or one step of it.

    uv run python pipeline.py            # every step, in order
    uv run python pipeline.py pull       # download source files (all spiders)
    uv run python pipeline.py browser    # browser downloads for robots-blocked files
    uv run python pipeline.py by_hand    # which files a person has to save, and a record of those that are there
    uv run python pipeline.py analyze    # read saved PDFs: text locally, findings with a model if a budget is set
    uv run python pipeline.py ingest     # load raw files into data/tracker.duckdb
    uv run python pipeline.py export     # write the site's JSON from the database
    uv run python pipeline.py inventory  # refresh inventory/ (list of source files)
    uv run python pipeline.py site       # build the static site into web/build

Several steps can be named: `pipeline.py ingest export site`.
`--only a,b` is passed to pull (spider names), analyze (document families),
ingest (loader names) and export (page names). `--force` re-runs ingest loaders whose inputs are unchanged.

The analyze step spends nothing until a budget is set in analysis/config.yaml,
and never repeats finished documents, --force or not: see analysis/__main__.py.

Every step is incremental: files the publisher has not changed are not
downloaded again, loaders whose inputs are unchanged are skipped, and JSON
files are rewritten only when their content changes. The ingest step also takes
the space left by replaced rows out of the database file. A failed step does not
stop the later ones, because each works with whatever is already on disk; the
exit code is non-zero if any step failed.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = ["pull", "browser", "by_hand", "analyze", "ingest", "export", "inventory", "site"]


def run(command, cwd=ROOT):
    print(f"\n$ {' '.join(str(part) for part in command)}", flush=True)
    return subprocess.run(command, cwd=cwd).returncode


def python(*args):
    return [sys.executable, *args]


def pull(only, force):
    listed = subprocess.run(python("-m", "scrapy", "list"), cwd=ROOT, capture_output=True, text=True)
    # Without this a broken spider file, or a misspelled name, would pass for a finished pull.
    unknown = sorted(set(only) - set(listed.stdout.split()))
    if listed.returncode or unknown:
        print(listed.stderr if listed.returncode else f"unknown spider: {', '.join(unknown)}")
        return 1
    spiders = [name for name in listed.stdout.split() if not only or name in only]
    logs = ROOT / "data" / "raw" / "_logs"
    logs.mkdir(parents=True, exist_ok=True)
    codes = []
    # One spider at a time: several share a site and its requested delay.
    for name in spiders:
        summary = logs / f"{name}.json"
        summary.unlink(missing_ok=True)
        log = logs / f"{name}.log"
        code = run(python("-m", "scrapy", "crawl", name, "-s", f"LOG_FILE={log}"))
        # A spider ends normally whatever it missed, so say what that was. One
        # without a summary did not finish.
        if summary.exists():
            print(
                ", ".join(
                    f"{count} {key.replace('_', ' ')}"
                    for key, count in json.loads(summary.read_text()).items()
                    if count
                )
                or "nothing to fetch"
            )
        else:
            code = code or 1
        if code:
            print(f"{name} did not finish: see {log}")
        codes.append(code)
    return max(codes, default=0)


def browser(only, force):
    return run(python("-m", "tracker_scrapers.browser_fetch"))


def by_hand(only, force):
    return run(python("-m", "tracker_scrapers.by_hand"))


def analyze(only, force):
    # force is for the loaders. Paid work is only repeated by running the analysis itself with it.
    command = python("-m", "analysis")
    if only:
        command += ["--only", ",".join(only)]
    return run(command)


def ingest(only, force):
    command = python("-m", "ingest")
    if only:
        command += ["--only", ",".join(only)]
    if force:
        command.append("--force")
    # Replaced rows leave unused space in the file. After a failure it stays as it is, to be looked at.
    return run(command) or run(python("-m", "ingest", "--compact"))


def export(only, force):
    command = python("-m", "export")
    if only:
        command += ["--only", ",".join(only)]
    return run(command)


def inventory(only, force):
    return run(python("inventory.py"))


def site(only, force):
    npm = shutil.which("npm")
    if not npm:
        print("npm not found: install Node.js to build the site")
        return 1
    web = ROOT / "web"
    if not (web / "node_modules").exists() and run([npm, "install"], cwd=web):
        return 1
    return run([npm, "run", "build"], cwd=web)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("steps", nargs="*", help=f"steps to run (default: all): {', '.join(STEPS)}")
    parser.add_argument(
        "--only", default="", help="comma-separated names for pull, analyze, ingest or export"
    )
    parser.add_argument("--force", action="store_true", help="re-run unchanged ingest loaders")
    args = parser.parse_args()

    unknown = [step for step in args.steps if step not in STEPS]
    if unknown:
        parser.error(f"unknown step: {', '.join(unknown)}")
    only = [name.strip() for name in args.only.split(",") if name.strip()]
    failed = []
    for step in [s for s in STEPS if not args.steps or s in args.steps]:
        if globals()[step](only, args.force):
            failed.append(step)
    print("\nfailed steps: " + ", ".join(failed) if failed else "\nall steps finished")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
