"""
Module 12 Consolidated QA Runner
=================================
Executes every automated Module 9-12 suite against the real codebase and
prints the evidence table used by the Module 12 automated-execution report.

Backend suites run with this interpreter; the two Node suites run against
the real frontend sources. Nothing is mocked except absent external
providers (documented as live-only evidence).

Usage:  cd backend && python run_module12_all.py
Exit code 0 only when every executed suite passes.
"""

import os
import sys
import json
import subprocess
import pathlib

os.environ["DISABLE_SQLALCHEMY_CEXT"] = "1"

ROOT = pathlib.Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

BACKEND_SUITES = [
    ("M12-VA-VI",   "test_module12_va_vi_suite.py"),
    ("M12-CI-PR",   "test_module12_ci_pr_suite.py"),
    ("M12-TS-AI-FR","test_module12_ts_ai_fr_suite.py"),
    ("M12-CS-OF-MF","test_module12_cs_of_mf_ui_rg_suite.py"),
    ("M12-QA-BE",   "test_module12_qa_suite.py"),
    ("M11-REL-BE",  "test_module11_reliability_suite.py"),
    ("M09-ORD-BE",  "test_module9_order_assistance_suite.py"),
    ("REG-ORDV2-BE","test_phase_order_v2_suite.py"),
    ("REG-VOICE-BE","test_phase_voice_order_suite.py"),
    ("REG-RECO-BE", "test_phase_recommendation_suite.py"),
    ("REG-TOOLS-BE","test_phase_tools_suite.py"),
]

FRONTEND_SUITES = [
    ("M12-QA-FE", "test-module12-suite.mjs"),
    ("M10-UI-FE", "test-module10-suite.mjs"),
]


def run_backend(suite_file):
    proc = subprocess.run(
        [sys.executable, str(BACKEND / suite_file)],
        cwd=str(BACKEND),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def run_frontend(suite_file):
    node = "node"
    proc = subprocess.run(
        [node, suite_file],
        cwd=str(FRONTEND),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def parse_counts(output):
    import re as _re
    passed = failed = None
    for line in output.splitlines():
        s = line.strip()
        if not s.startswith("RESULTS:"):
            continue
        body = s.split("RESULTS:", 1)[1]
        # Format A: "15/15 PASSED"
        m = _re.search(r"(\d+)\s*/\s*(\d+)\s+PASSED", body)
        if m:
            passed = int(m.group(1))
            failed = int(m.group(2)) - passed
            break
        # Format B: "12 PASSED / 0 FAILED"
        m = _re.search(r"(\d+)\s+PASSED\s*/\s*(\d+)\s+FAILED", body)
        if m:
            passed = int(m.group(1))
            failed = int(m.group(2))
            break
    skipped = "[SKIP]" in output
    return passed, failed, skipped


def main():
    rows = []
    all_ok = True

    for label, suite in BACKEND_SUITES:
        code, out = run_backend(suite)
        passed, failed, skipped = parse_counts(out)
        status = "PASS" if code == 0 else "FAIL"
        if code != 0:
            all_ok = False
        rows.append({
            "suite_id": label, "target": suite, "layer": "backend",
            "status": status, "exit_code": code,
            "passed": passed, "failed": failed,
            "notes": "live-DB cases auto-skipped" if skipped else "",
        })

    for label, suite in FRONTEND_SUITES:
        try:
            code, out = run_frontend(suite)
        except Exception as exc:
            code, out = 1, f"frontend runner error: {exc}"
        passed, failed, skipped = parse_counts(out)
        status = "PASS" if code == 0 else "FAIL"
        if code != 0:
            all_ok = False
        rows.append({
            "suite_id": label, "target": f"frontend/{suite}", "layer": "frontend",
            "status": status, "exit_code": code,
            "passed": passed, "failed": failed, "notes": "",
        })

    print("=" * 74)
    print("MODULE 12 CONSOLIDATED AUTOMATED QA EVIDENCE")
    print("=" * 74)
    for row in rows:
        print(
            f"{row['suite_id']:<14} {row['status']:<5} exit={row['exit_code']} "
            f"passed={row['passed'] if row['passed'] is not None else 'n/a'} "
            f"failed={row['failed'] if row['failed'] is not None else 'n/a'} "
            f"{row['notes']}"
        )
        print(f"               target: {row['target']}")
    executed = len(rows)
    passed_suites = sum(1 for r in rows if r["status"] == "PASS")
    checks = sum(r["passed"] or 0 for r in rows)
    print("-" * 74)
    print(f"SUITES EXECUTED: {executed}   PASSED: {passed_suites}   FAILED: {executed - passed_suites}")
    print(f"AUTOMATED CHECKS PASSED (summed): {checks}")
    print(f"BLOCKED / NOT-RUN (live-only evidence): see audit/MODULE_12_TEST_PLAN.md")
    print("=" * 74)

    (BACKEND / "module12_qa_results.json").write_text(
        json.dumps(rows, indent=2), encoding="utf-8"
    )
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
