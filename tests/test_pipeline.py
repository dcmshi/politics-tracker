"""pipeline.py's arguments. The steps themselves are replaced, so nothing runs."""

import subprocess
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
        (step, [], False)
        for step in ("pull", "browser", "by_hand", "analyze", "ingest", "export", "inventory", "site")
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
    assert commands == [
        ["-m", "ingest", "--only", "federal,toronto", "--force"],
        ["-m", "ingest", "--compact"],
        ["-m", "export"],
    ]


def test_analysis_is_never_forced(monkeypatch):
    commands = []
    monkeypatch.setattr(pipeline, "run", lambda command, **_: commands.append(command[1:]) or 0)
    pipeline.analyze(["pbo"], True)
    assert commands == [["-m", "analysis", "--only", "pbo"]]


def test_database_is_compacted_only_after_a_good_ingest(monkeypatch):
    commands = []
    codes = {"--force": 1, "--compact": 0}

    def run(command, **_):
        commands.append(command[-1])
        return codes.get(command[-1], 0)

    monkeypatch.setattr(pipeline, "run", run)
    assert pipeline.ingest([], True) == 1
    assert commands == ["--force"]
    codes["--compact"] = 1  # for example, another program has the file open
    assert pipeline.ingest([], False) == 1
    assert commands == ["--force", "ingest", "--compact"]


def test_pull_says_what_each_spider_missed(monkeypatch, tmp_path, capsys):
    logs = tmp_path / "data" / "raw" / "_logs"
    logs.mkdir(parents=True)
    (logs / "crashes.json").write_text('{"downloaded": 9}')  # left by an earlier run

    def crawl(command, **_):
        name = command[4]
        if name == "works":
            (logs / "works.json").write_text('{"unchanged": 5, "failed": 2, "pages_failed": 0}')
        return 0

    listed = subprocess.CompletedProcess([], 0, stdout="works\ncrashes\n")
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    monkeypatch.setattr(pipeline, "run", crawl)
    monkeypatch.setattr(pipeline.subprocess, "run", lambda *_, **__: listed)
    assert pipeline.pull([], False) == 1
    printed = capsys.readouterr().out
    assert "5 unchanged, 2 failed\n" in printed
    assert "crashes did not finish" in printed
    assert "9 downloaded" not in printed


@pytest.mark.parametrize(
    ("code", "only", "said"), [(1, [], "ImportError"), (0, ["elsewhere"], "unknown spider: elsewhere")]
)
def test_pull_fails_when_there_is_no_spider_to_run(monkeypatch, capsys, code, only, said):
    # A broken spider file lists none, which used to pass for a finished pull.
    listed = subprocess.CompletedProcess([], code, stdout="" if code else "statcan\n", stderr="ImportError")
    monkeypatch.setattr(pipeline.subprocess, "run", lambda *_, **__: listed)
    monkeypatch.setattr(pipeline, "run", lambda *_, **__: pytest.fail("nothing should run"))
    assert pipeline.pull(only, False) == 1
    assert said in capsys.readouterr().out
