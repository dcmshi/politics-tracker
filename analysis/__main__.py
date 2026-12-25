"""Read saved documents:  uv run python -m analysis [text|eval|ocr|prices] [options]

In this order, each step after the first with a key and a budget:

    1. uv run python -m analysis --dry-run           # pages, tokens and cost; nothing is sent
    2. uv run python -m analysis eval --budget 5     # compare candidate models (cost: eval --dry-run)
    3. choose the models under "jobs" in config.yaml
    4. uv run python -m analysis ocr --budget 2      # read the scanned pages, twice, and compare
    5. uv run python -m analysis --only pbo --limit 5 --budget 2        # then the rest

Other uses:

    uv run python -m analysis text                       # only read the text layer, on this machine
    uv run python -m analysis prices                     # compare the price table with OpenRouter's
    uv run python -m analysis --dry-run --model escalate=google/gemini-helium@medium

--only takes families from documents.yaml, or parts of a file name with a dot in it (report.pdf).
Requests need OPENROUTER_API_KEY, in the environment or in .env, and a budget: --budget, or
per_run_usd in config.yaml. Without either the step reads text locally and prints the estimate.
Documents already done with the same file, prompt, format and models are skipped.
Documents that are held (`held: true` in sources.yaml) are never sent, even if named: only "text"
and --dry-run, which stay on this machine, take them.
"""

import argparse
import io
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from analysis import estimate, evaluate, extract, inventory, ocr, settings
from analysis.client import KEY_NAME, Budget, Client, Stop, api_key

API_URL = "https://openrouter.ai/api/v1"


def money(value):
    if value < 0:
        raise argparse.ArgumentTypeError("a budget cannot be negative")
    return value


def arguments():
    parser = argparse.ArgumentParser(prog="python -m analysis", description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", nargs="?", default="run", choices=["run", "text", "eval", "ocr", "prices"])
    parser.add_argument("--only", default="", help="comma-separated families or file names")
    parser.add_argument("--limit", type=int, help="at most this many documents per family, newest first")
    parser.add_argument("--dry-run", action="store_true", help="print pages, tokens and cost; send nothing")
    parser.add_argument("--force", action="store_true", help="do finished documents again")
    parser.add_argument("--skip-eval", action="store_true", help="run without comparing models first")
    parser.add_argument("--retry-failed", action="store_true", help="ask again for the parts in review")
    parser.add_argument(
        "--model", action="append", default=[], metavar="JOB=MODEL", help="use another model in this run"
    )
    parser.add_argument("--budget", type=lambda text: money(float(text)), help="most to spend, in US dollars")
    return parser.parse_args()


def get(address):
    response = requests.get(f"{API_URL}/{address}", timeout=60)
    return response.json()["data"] if response.status_code == 200 else None


def price_state(model, sellers, private):
    """What is wrong with our price ceiling for a model, given who sells it. Empty if nothing is.

    ``private`` are the names of the sellers known not to keep prompts, or None if any will do.
    """
    fitting = []
    for seller in sellers:
        price = seller["pricing"]
        now = [float(price[name]) * 1e6 for name in ("prompt", "completion")]
        usual = [amount / (1 - float(price.get("discount") or 0)) for amount in now]
        able = "structured_outputs" in seller["supported_parameters"]
        if able and (private is None or seller["tag"] in private) and fits(now, model):
            fitting.append(fits(usual, model))
    if not fitting:
        return "NO PROVIDER FITS: requests will fail"
    if not any(fitting):
        return "ONLY A PROMOTION FITS: requests will fail when it ends"
    return ""


def fits(price, model):
    return price[0] <= model.input * 1.0001 and price[1] <= model.output * 1.0001


def cheapest(sellers):
    """The lowest listed price, and by how much it is reduced for now."""
    price = min((seller["pricing"] for seller in sellers), key=lambda price: float(price["prompt"]))
    cut = float(price.get("discount") or 0)
    now = " / ".join(f"{float(price[name]) * 1e6:g}" for name in ("prompt", "completion"))
    return f"{now} ({cut:.0%} off for now)" if cut else now


def compare_prices(config):
    """Print our price ceilings beside what the providers ask. Needs no key. Returns the warnings."""
    private = None
    if config.config["requests"]["provider"].get("data_collection") == "deny":
        private = {(seller["model_id"], seller["tag"]) for seller in get("endpoints/zdr") or []}
    rows, wrong = [], 0
    for model in config.models.values():
        sellers = (get(f"models/{model.id}/endpoints") or {}).get("endpoints") or []
        tags = None if private is None else {tag for name, tag in private if name == model.id}
        state = price_state(model, sellers, tags)
        wrong += bool(state)
        rows.append(
            [model.id, f"{model.input:g} / {model.output:g}", cheapest(sellers) if sellers else "-", state]
        )
    print(estimate.table(["model", "most we pay", "cheapest listed", ""], rows))
    if private is not None:
        print("Only providers on OpenRouter's list of those that keep no data were counted as fitting.")
    return wrong


def use_models(config, choices):
    """Put other models in place of the configured ones for this run: ["ocr=<model>", ...]."""
    for choice in choices:
        job, _, name = choice.partition("=")
        if job not in config.config["jobs"]:
            raise SystemExit(f"{job} is not a job: use one of {', '.join(config.config['jobs'])}")
        config.named(name)
        config.config["jobs"][job]["model"] = name


def read_scans(client, config, documents):
    """Read every page without text, and again with the second reader. Returns why it stopped, or None."""
    pages = missing = differing = 0
    for document in documents:
        own = extract.own_pages(config, document)
        try:
            not_read, doubts = ocr.read_pages(client, config, document, own)
        except Stop as error:
            return str(error)
        pages += document.ocr_pages
        missing += len(not_read)
        differing += len(doubts)
        for number, numbers in doubts.items():
            print(f"{document.path.name}, page {number}: only one reading has {', '.join(numbers[:12])}")
        if not_read:
            print(f"{document.path.name}: could not read pages {', '.join(map(str, not_read))}")
    print(f"\n{pages} scanned pages: {missing} not read, {differing} on which the two readings differ")
    return None


def run(client, config, documents):
    """Analyze documents, several at once. Returns (done, in review, why it stopped)."""
    done, review, stopped = 0, 0, None
    with ThreadPoolExecutor(config.config["requests"]["concurrency"]) as pool:
        waiting = {pool.submit(extract.analyze, client, config, item): item for item in documents}
        for future in as_completed(waiting):
            document = waiting[future]
            if future.cancelled():
                continue
            name = f"{document.family.name}/{document.path.name}"
            try:
                result = future.result()
            except Stop as error:
                stopped = stopped or str(error)
                for other in waiting:
                    other.cancel()
                continue
            except Exception as error:  # one bad file must not end the run
                review += 1
                print(f"FAILED  {name}: {type(error).__name__}: {error}")
                continue
            if result is None:
                print(f"empty   {name}")
                continue
            failed = len(result["failed_parts"])
            review += bool(failed)
            done += not failed
            records = sum(len(result.get(key, [])) for key in extract.LISTS)
            print(
                f"{'review ' if failed else 'ok     '} {name}: {records} records, "
                f"{len(result['rejected'])} rejected, ${result['usage']['cost_usd']:.4f}"
            )
    return done, review, stopped


def main():
    args = arguments()
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")  # titles hold letters a Windows console may lack
    config = settings.load()
    use_models(config, args.model)
    if args.command == "prices":
        return 1 if compare_prices(config) else 0

    only = [name.strip() for name in args.only.split(",") if name.strip()]
    documents = inventory.documents(config, only, args.limit)
    if not documents:
        print(f"No saved document matches. Families: {', '.join(config.families)}")
        return 0
    if args.command == "text":
        print(estimate.report(config, documents))
        return 0

    if not args.dry_run:
        kept = [item for item in documents if not item.family.held]
        if len(kept) < len(documents):
            print(f"held until their publisher agrees, so left out: {len(documents) - len(kept):,} documents")
        documents = kept
    waiting = documents
    if args.command == "run" and not args.force:
        waiting = [item for item in documents if not extract.is_done(config, item, not args.retry_failed)]
        print(f"{len(documents) - len(waiting):,} documents are done, {len(waiting):,} to do")
    if args.command == "ocr":
        waiting = [item for item in documents if item.ocr_pages]
    if not waiting:
        return 0
    per_run = config.config["budget"]["per_run_usd"] if args.budget is None else args.budget
    key = None if args.dry_run or not per_run else api_key(settings.ROOT)
    if key is None and args.command == "eval":
        print(evaluate.cost_report(config, waiting))
        print("\nNothing was sent." if args.dry_run else "\nNothing was sent: a budget and a key are needed.")
        return 0
    if key is None:
        print(estimate.report(config, waiting, [item.path.name for item in waiting if item.error]))
        if other := inventory.unlisted(config):
            names = ", ".join(path.name for path in other)
            print(f"{len(other)} saved PDFs are in no family, or skipped by it: {names[:300]}")
        if not args.dry_run:
            why = f"{KEY_NAME} is not set" if per_run else "the budget is 0 (see --budget)"
            print(f"\nNothing was sent: {why}.")
        return 0

    if args.command == "run" and not (args.skip_eval or evaluate.was_run(config)):
        print("Nothing was sent: compare the candidate models first (eval), or add --skip-eval.")
        return 1

    ledger = config.extracted / "spend.jsonl"
    budget = Budget(per_run, config.config["budget"]["total_usd"], ledger)
    client = Client(key, config, budget)
    if args.command == "eval":
        path = evaluate.run(client, config, waiting, Stop)
        print(path.read_text(encoding="utf-8"))
        print(f"Saved in {path.parent}")
        print('Next: choose the models under "jobs" in analysis/config.yaml, then run "ocr".')
        stopped, review = None, 0
    elif args.command == "ocr":
        stopped, review = read_scans(client, config, waiting), 0
    else:
        if args.force:
            for document in waiting:
                shutil.rmtree(extract.parts_folder(config, document), ignore_errors=True)
        done, review, stopped = run(client, config, waiting)
        print(f"\n{done} done, {review} need a look, {len(waiting) - done - review} left")
    print(f"${budget.spent:.4f} spent in this run, ${budget.spent_before + budget.spent:.4f} in all")
    if stopped:
        print(f"Stopped: {stopped}. Run it again to go on where it stopped.")
    return 1 if review or stopped else 0


if __name__ == "__main__":
    sys.exit(main())
