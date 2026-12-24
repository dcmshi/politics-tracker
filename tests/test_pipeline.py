"""pipeline.py's arguments. The steps themselves are replaced, so nothing runs."""

import sys

import pytest

import pipeline


@pytest.fixture
def run(monkeypatch):
    """Run pipeline.py with arguments; returns the exit code and (step, only, force) calls."""
    calls = []
    failing = set()

    def fake(step):
        def record(only, force):
            calls.append((step, only, force))
            return 1 if step in failing else 0

        return record

    for step in pipeline.STEPS:
        monkeypatch.setattr(pipeline, step, fake(step))

    def main(*arguments, fail=()):
        failing.update(fail)
        monkeypatch.setattr(sys, "argv", ["pipeline.py", *arguments])
        return pipeline.main(), calls

    return main


def test_all_steps_run_in_order(run):
    code, calls = run()
    assert code == 0
    assert calls == [
        (step, [], False) for step in ("pull", "browser", "ingest", "export", "inventory", "site")
    ]


def test_named_steps_run_in_pipeline_order(run):
    assert [step for step, *_ in run("site", "ingest", "export")[1]] == ["ingest", "export", "site"]


def test_options_reach_the_steps(run):
    assert run("ingest", "--only", "federal, ontario.payments,", "--force")[1] == [
        ("ingest", ["federal", "ontario.payments"], True)
    ]


def test_unknown_step_is_rejected_before_anything_runs(run, capsys):
    with pytest.raises(SystemExit) as stopped:
        run("ingest", "exprot")
    assert stopped.value.code == 2
    assert "unknown step: exprot" in capsys.readouterr().err
    assert run("export")[1] == [("export", [], False)]


def test_failed_step_does_not_stop_later_ones(run, capsys):
    code, calls = run("ingest", "export", fail=["ingest"])
    assert code == 1
    assert [step for step, *_ in calls] == ["ingest", "export"]
    assert "failed steps: ingest" in capsys.readouterr().out


def test_commands_built_for_ingest_and_export(monkeypatch):
    commands = []
    monkeypatch.setattr(pipeline, "run", lambda command, **_: commands.append(command[1:]) or 0)
    pipeline.ingest(["federal", "toronto"], True)
    pipeline.export([], False)
    assert commands == [["-m", "ingest", "--only", "federal,toronto", "--force"], ["-m", "export"]]
