"""Requests to OpenRouter, and the budget that no request can go over.

Before a request is sent, the most it can cost is set aside; if that does not fit in what is left,
nothing is sent and the run stops. The price ceiling goes with the request, so OpenRouter refuses
it rather than charge more. Every charge is written to a ledger, from which the total is counted.
"""

import json
import os
import random
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime

import requests

URL = "https://openrouter.ai/api/v1/chat/completions"
KEY_NAME = "OPENROUTER_API_KEY"
RETRY = {408, 429, 500, 502, 503, 504, 520, 522, 524, 529}
MANY_FAILURES = 10  # requests in a row that did not work: something is wrong with all of them


class Stop(Exception):
    """The run cannot go on: no budget, no credits or no access."""


class BudgetReached(Stop):
    pass


class RequestFailed(Exception):
    """One request did not work. Others may."""


def api_key(root):
    """The key from the environment or the .env file, or None. Never print it."""
    if key := os.environ.get(KEY_NAME, "").strip():
        return key
    path = root / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip().removeprefix("export ").strip() == KEY_NAME:
                return value.strip().strip("\"'") or None
    return None


class Budget:
    """What a run may still spend. Safe to use from several threads."""

    def __init__(self, per_run, total, ledger):
        self.per_run, self.total, self.ledger = per_run, total, ledger
        self.spent = self.reserved = 0.0
        self.spent_before = spent_so_far(ledger)
        self._lock = threading.Lock()

    @property
    def left(self):
        used = self.spent + self.reserved
        return min(self.per_run - used, self.total - self.spent_before - used)

    def reserve(self, most):
        with self._lock:
            if most > self.left:
                raise BudgetReached(
                    f"the budget is used up: ${self.spent:.4f} spent in this run, "
                    f"${self.spent_before + self.spent:.4f} in all; the next request could cost ${most:.4f}"
                )
            self.reserved += most

    def settle(self, most, cost, entry):
        """Replace what was set aside with the real cost, and write it down."""
        with self._lock:
            self.reserved -= most
            self.spent += cost
            if cost or entry.get("model"):
                self.ledger.parent.mkdir(parents=True, exist_ok=True)
                with open(self.ledger, "a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"at": now(), "cost": cost, **entry}) + "\n")

    def release(self, most):
        with self._lock:
            self.reserved -= most


def spent_so_far(ledger):
    if not ledger.exists():
        return 0.0
    return sum(json.loads(line)["cost"] for line in ledger.read_text(encoding="utf-8").splitlines())


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class Reply:
    text: str
    finish: str | None
    model: str
    input_tokens: int
    output_tokens: int
    cost: float
    seconds: float
    annotations: list


class Client:
    def __init__(self, key, settings, budget, session=None, sleep=time.sleep):
        self.key, self.budget, self.sleep = key, budget, sleep
        self.options = settings.config["requests"]
        self.session = session or requests.Session()
        self._pace = threading.Lock()
        self._next = 0.0
        self.failures = 0  # in a row

    def ask(self, model, messages, max_tokens, input_tokens, schema=None, plugins=None, fee=0.0):
        """Send one request and return the Reply.

        ``input_tokens`` is our estimate, used to set money aside. ``fee`` is what a plugin costs
        on top of the tokens.
        """
        body = {
            "model": model.id,
            "messages": messages,
            "max_tokens": max_tokens,
            "reasoning": {"effort": model.reasoning},
            "provider": {
                **self.options["provider"],
                "max_price": {"prompt": model.input, "completion": model.output},
            },
        }
        if schema:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "document_facts", "strict": True, "schema": schema},
            }
        if plugins:
            body["plugins"] = plugins
        most = model.cost(1.5 * input_tokens, max_tokens) + fee
        self.budget.reserve(most)
        try:
            reply = self._send(body, model, fee)
        except requests.ReadTimeout as error:
            # The answer may have been written and charged for, so count it as if it was.
            self.budget.settle(most, most, {"model": model.id, "note": "timed out; cost assumed"})
            raise self._failed("no answer in time") from error
        except RequestFailed as error:
            self.budget.release(most)
            raise self._failed(str(error)) from error
        except BaseException:
            self.budget.release(most)
            raise
        self.failures = 0
        self.budget.settle(
            most,
            reply.cost,
            {"model": model.id, "input_tokens": reply.input_tokens, "output_tokens": reply.output_tokens},
        )
        return reply

    def _failed(self, problem):
        self.failures += 1
        if self.failures >= MANY_FAILURES:
            return Stop(f"{self.failures} requests in a row failed, the last because: {problem}")
        return RequestFailed(problem)

    def _wait_turn(self):
        with self._pace:
            start = max(self._next, time.monotonic())
            self._next = start + 60 / self.options["per_minute"]
        if (delay := start - time.monotonic()) > 0:
            self.sleep(delay)

    def _send(self, body, model, fee):
        headers = {"Authorization": f"Bearer {self.key}", "X-OpenRouter-Title": self.options["app_title"]}
        problem = "no attempt was made"
        for attempt in range(self.options["retries"] + 1):
            self._wait_turn()
            started, wait = time.monotonic(), None
            try:
                response = self.session.post(
                    URL, json=body, headers=headers, timeout=(30, self.options["timeout_seconds"])
                )
            except requests.ReadTimeout:
                raise
            except requests.RequestException as error:
                problem = type(error).__name__  # its text could repeat the request
            else:
                status, answer = response.status_code, _json(response)
                # A provider that fails after the answer has begun is reported inside a 200.
                error = answer.get("error") or (_choice(answer) or {}).get("error")
                if error and status == 200:
                    status = error.get("code") if isinstance(error.get("code"), int) else 502
                if status == 200 and _choice(answer):
                    return _reply(answer, model, fee, time.monotonic() - started)
                message = str((error or {}).get("message", ""))[:300]
                problem = f"HTTP {status}: {message}"
                wait = _seconds(response.headers.get("Retry-After"))
                if _is_final(status, error or {}, wait):
                    raise Stop(f"OpenRouter refused the key or the spending ({problem})")
                if status not in (200, 402, *RETRY):
                    raise RequestFailed(problem)
            if attempt < self.options["retries"]:
                backoff = self.options["backoff_seconds"] * 2**attempt
                self.sleep(wait if wait is not None else backoff * random.uniform(0.75, 1.25))
        raise RequestFailed(f"gave up after {self.options['retries'] + 1} attempts ({problem})")


def _is_final(status, error, wait):
    """Whether no later request would work either: a bad key, no credits, a spending limit.

    A 402 that says how long to wait only means that too much is under way at once, and a 403
    without a limit is about the one request.
    """
    limit = (error.get("metadata") or {}).get("limit_source")
    return status == 401 or (status == 402 and wait is None) or (status == 403 and bool(limit))


def _json(response):
    try:
        answer = response.json()
    except ValueError:
        return {}
    return answer if isinstance(answer, dict) else {}


def _choice(answer):
    return (answer.get("choices") or [None])[0]


def _seconds(value):
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return None


def _reply(answer, model, fee, seconds):
    choice, usage = _choice(answer), answer.get("usage") or {}
    message = choice.get("message") or {}
    read, written = usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0
    cost = usage.get("cost")
    if cost is None:  # not reported: work it out at the most it can be
        cost = model.cost(read, written) + fee
    return Reply(
        text=message.get("content") or "",
        finish=choice.get("finish_reason"),
        model=answer.get("model") or model.id,
        input_tokens=read,
        output_tokens=written,
        cost=float(cost),
        seconds=seconds,
        annotations=message.get("annotations") or [],
    )
