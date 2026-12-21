"""Cross-platform implementations of the public Makefile targets."""

import argparse
import os
import subprocess
import sys
import time
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
VENV = ROOT / ".venv"
WINDOWS = os.name == "nt"
PYTHON = VENV / ("Scripts/python.exe" if WINDOWS else "bin/python")
NPM = "npm.cmd" if WINDOWS else "npm"


def command(args, cwd=ROOT, **kwargs):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), cwd=cwd, check=True, **kwargs)


def run(target):
    python = str(PYTHON if PYTHON.exists() else sys.executable)
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "engine"), str(ROOT), env.get("PYTHONPATH", "")]
    )
    env["NEXT_TELEMETRY_DISABLED"] = "1"
    if target == "setup":
        if not PYTHON.exists():
            venv.create(VENV, with_pip=False)
        command(
            [sys.executable, "-m", "pip", "--python", PYTHON, "install", "-e", ".[dev]"]
        )
        command([NPM, "install", "--no-audit", "--no-fund"], WEB)
    elif target == "test":
        command(
            [
                python,
                "-m",
                "pytest",
                "-q",
                "--cov=metricguard",
                "--cov-report=term",
                "--cov-report=json:.coverage.json",
                "--junitxml=.pytest.xml",
                "--cov-fail-under=85",
            ],
            env=env,
        )
        command([python, "scripts/badges.py"], env=env)
    elif target == "benchmark":
        command([python, "-m", "bench.label_sample"], env=env)
        command([python, "-m", "bench.run_benchmark"], env=env)
        command([python, "scripts/readme_results.py"], env=env)
        command([python, "-m", "metricguard.agent.walkthrough"], env=env)
        command([python, "scripts/site_data.py"], env=env)
        command([python, "scripts/rules_doc.py"], env=env)
        command([python, "scripts/gate.py"], env=env)
    elif target == "package":
        command([python, "-m", "build", "--outdir", "dist"], env=env)
    elif target == "llm-baseline":
        command([python, "-m", "bench.llm_baseline"], env=env)
    elif target == "realworld":
        command([python, "-m", "bench.realworld"], env=env)
    elif target == "web-build":
        command([NPM, "run", "build"], WEB, env=env)
    elif target == "lint":
        command(
            [python, "-m", "ruff", "check", "engine", "api", "bench", "scripts"],
            env=env,
        )
        command([python, "-m", "mypy"], env=env)
        command([NPM, "run", "lint"], WEB)
        command([NPM, "run", "typecheck"], WEB)
    elif target == "dev":
        command(["node", "scripts/browser-engine.mjs"], WEB)
        processes = []
        try:
            for args, cwd in [
                ([python, "api/audit.py"], ROOT),
                (["node", "node_modules/next/dist/bin/next", "dev", "-p", "3000"], WEB),
            ]:
                processes.append(subprocess.Popen(args, cwd=cwd, env=env))
            while all(p.poll() is None for p in processes):
                time.sleep(0.3)
            raise SystemExit(
                next(p.returncode for p in processes if p.returncode is not None)
            )
        except KeyboardInterrupt:
            pass
        finally:
            for p in processes:
                p.terminate()
            for p in processes:
                p.wait()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "target", choices=["setup", "test", "benchmark", "realworld", "web-build", "lint", "dev", "package", "llm-baseline"]
    )
    run(ap.parse_args().target)
