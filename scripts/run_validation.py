"""Run the selected validation suite and build the local QA artifacts."""

import argparse
import json
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from scripts.validation_reporting import generate
from scripts.validation_workbooks import DATA, ROOT


MODES = {
    "backend": ["-m", "not browser"],
    "equipment-browser": ["-m", "browser and equipment"],
    "plant-browser": ["-m", "browser and plant"],
    "full": [],
}


def statistics(path):
    if not path.is_file():
        return "No pytest XML available"
    cases = list(ET.parse(path).iter("testcase"))
    failed = sum(case.find("failure") is not None for case in cases)
    errors = sum(case.find("error") is not None for case in cases)
    skipped = sum(case.find("skipped") is not None for case in cases)
    passed = len(cases) - failed - errors - skipped
    return (f"{len(cases)} pytest cases · {passed} passed · {failed} failed · "
            f"{errors} errors · {skipped} skipped. See the log for subtests.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES, default="full")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--report-only", type=Path, help="Regenerate reports from a completed run.")
    args = parser.parse_args()
    output = (args.report_only or args.output or
              ROOT / "validation_reports" / datetime.now().strftime("%Y%m%d-%H%M%S") ).resolve()
    if output == DATA or output.is_relative_to(DATA):
        parser.error("Validation reports cannot be written into the source workbook directory.")
    exit_code = 0
    if args.report_only is None:
        if (output / "results.json").exists():
            parser.error("That folder already contains evidence. Use a new output path or --report-only.")
        output.mkdir(parents=True, exist_ok=True)

        def version(*args):
            return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

        (output / "run-source.json").write_text(json.dumps({
            "branch": version("branch", "--show-current"),
            "parent_revision": version("rev-parse", "HEAD"),
            "tracked_changes": bool(version("status", "--porcelain", "--untracked-files=no")),
        }, indent=2), encoding="utf-8")
        env = os.environ | {"SAMAVESH_VALIDATION_OUTPUT": str(output),
                            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
        command = [sys.executable, "-m", "pytest", "tests", "-q", "--tb=short", "--show-capture=no",
                   f"--junitxml={output / 'pytest.xml'}", *MODES[args.mode]]
        with (output / "pytest.log").open("w", encoding="utf-8") as log:
            with subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                  errors="replace") as child:
                for line in child.stdout:
                    print(line, end="", flush=True)
                    log.write(line)
                    log.flush()
                exit_code = child.wait()
    if not (output / "results.json").is_file():
        print(f"No dataset evidence was written to {output}. Inspect the pytest log.", file=sys.stderr)
        return exit_code or 1
    baseline = subprocess.check_output(["git", "rev-parse", "d545312"], cwd=ROOT, text=True).strip()
    generate(output, baseline, statistics(output / "pytest.xml"))
    print(f"Reports: {output}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
