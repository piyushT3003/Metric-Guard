"""Step 6: finding-code table, CI regression gate and packaging metadata."""

import copy
import json
import subprocess
import sys
import tomllib
from pathlib import Path

import metricguard
from metricguard.codes import CATALOG
from metricguard.compare import RULES
from metricguard.detectors import conformity

from scripts import gate, rules_doc

ROOT = Path(__file__).resolve().parents[2]


def test_detector_severities_match_the_code_table():
    for rule in [*RULES, conformity]:
        assert CATALOG["MG-" + rule.CODE]["severity"] == rule.SEVERITY


def test_rules_doc_is_generated_from_the_catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(rules_doc, "OUT", tmp_path / "RULES.md")
    rules_doc.main()
    assert (tmp_path / "RULES.md").read_text() == (ROOT / "docs/RULES.md").read_text()
    for code in CATALOG:
        assert f"`{code}`" in (ROOT / "docs/RULES.md").read_text()


def test_gate_passes_on_checked_in_results_and_fails_on_regression(capsys):
    results = json.loads((ROOT / "bench/results/results.json").read_text())
    config = json.loads((ROOT / "bench/gate.json").read_text())
    assert gate.check(results, config) == []
    worse = copy.deepcopy(results)
    worse["splits"]["unseen_families"]["MetricGuard"]["false_positive_rate"] += 0.05
    worse["models"]["MetricGuard"]["f1"] -= 0.03
    problems = gate.check(worse, config)
    assert len(problems) == 2 and "FAIL" in capsys.readouterr().out
    within = copy.deepcopy(results)
    within["splits"]["guard"]["verdict_accuracy"] -= 0.01
    assert gate.check(within, config) == []
    missing = copy.deepcopy(results)
    missing["splits"]["guard"]["block"]["recall"] = None
    assert gate.check(missing, config) == ["guard.block_recall: missing from results"]


def test_version_is_consistent_and_changelog_has_it():
    meta = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert metricguard.__version__ == meta["version"]
    assert f"## [{meta['version']}]" in (ROOT / "CHANGELOG.md").read_text()
    assert "bench" not in tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["setuptools"]["packages"]


def test_cli_version_flag():
    out = subprocess.run(
        [sys.executable, "-m", "metricguard.cli", "--version"], capture_output=True, text=True, check=True
    ).stdout
    assert metricguard.__version__ in out
