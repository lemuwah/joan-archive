#!/usr/bin/env python3
"""Read-only public stewardship audit. Never edits archive content."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

PUBLIC_PAGES = (
    "index.html",
    "analysis.html",
    "joan-constellation.html",
)

AUTHORITY_TESTS = (
    "research_control/regression_tests/test_person_identity_authority.py",
    "research_control/regression_tests/test_public_projection_authority.py",
)

EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?1[-. ])?(?:\(?\d{3}\)?[-. ])\d{3}[-. ]\d{4}(?!\d)"
)
IDENTITY_ASSERTION_RE = re.compile(
    r"\bAnashuecot\s+(?:was|is)\s+Joan\s+Greene\b"
    r"|\bJoan\s+Greene\s+(?:was|is)\s+Anashuecot\b",
    re.IGNORECASE,
)
IDENTITY_QUESTION_RE = re.compile(
    r"\bIs\s+Anashuecot\s+the\s+same\s+person\s+as\s+"
    r"Joan\s+Greene\s*\?",
    re.IGNORECASE,
)
DIFFERS_EDGE_RE = re.compile(
    r"""\{\s*source\s*:\s*["']joan["']\s*,\s*"""
    r"""target\s*:\s*["']anashuecot["']\s*,\s*"""
    r"""type\s*:\s*["']differs["']\s*\}""",
    re.IGNORECASE,
)
INDIGENOUS_CONTEXT_RE = re.compile(
    r"\b(?:Narragansett|Indigenous|Native American|Anashuecot|"
    r"sachem|tribal governance|Indigenous identity)\b",
    re.IGNORECASE,
)
EXTERNAL_INTERPRETATION_RE = re.compile(
    r"EXTERNAL\s+INTERPRETATION", re.IGNORECASE
)

# This is the explicitly named example in the repository's manual checklist.
KNOWN_HELPER_RE = re.compile(r"\bCarlson\b", re.IGNORECASE)
ALLOWED_INSTITUTIONAL_EMAILS = {"contact@sos.ri.gov"}


def finding(rule, status, path, message, next_action):
    return {
        "rule": rule,
        "status": status,
        "path": str(path),
        "message": message,
        "next_action": next_action,
    }


def audit(root, run_authority_tests=True):
    """Inspect public files and return a report; do not write to the repo."""
    root = Path(root).resolve()
    findings = []

    for relative in PUBLIC_PAGES:
        path = root / relative
        if not path.is_file():
            findings.append(finding(
                "PUB-001", "FAIL", relative,
                "Required public page is missing.",
                "Restore or explicitly review the page mapping."
            ))
            continue

        # Read-only: no normalization or writes.
        content = path.read_text(encoding="utf-8")
        lines = content.splitlines()

        # A question is not an identity assertion. Flag only when the same
        # page also encodes an explicit Joan–Anashuecot "differs" edge.
        if IDENTITY_QUESTION_RE.search(content) and DIFFERS_EDGE_RE.search(content):
            question_line = next(
                number
                for number, line in enumerate(lines, 1)
                if IDENTITY_QUESTION_RE.search(line)
            )
            findings.append(finding(
                "ID-002", "REVIEW", f"{relative}:{question_line}",
                "Public wording poses an identity question while the same "
                "page records Joan and Anashuecot as differing. This is a "
                "consistency review, not a historical verdict.",
                "Review the wording against the recorded relationship and "
                "research history. Preserve uncertainty; do not auto-rewrite."
            ))

        # CARE-B is reported once per page, not once per matching line.
        # A marker routes the review; it does not establish approval.
        if any(INDIGENOUS_CONTEXT_RE.search(line) for line in lines):
            if not EXTERNAL_INTERPRETATION_RE.search(content):
                findings.append(finding(
                    "CAREB-001", "REVIEW", relative,
                    "Indigenous-related content on this page needs "
                    "contextual and authority review; the page lacks the "
                    "archive's EXTERNAL INTERPRETATION marker.",
                    "Inspect the relevant passages and their sources. "
                    "Determine whether the marker applies; software cannot "
                    "certify community or scholarly approval."
                ))
            else:
                findings.append(finding(
                    "CAREB-002", "REVIEW", relative,
                    "Indigenous-related content appears on this page. "
                    "A marker alone does not establish that the passages "
                    "meet CARE-B responsibilities.",
                    "Review authority, provenance, context, potential "
                    "harm, and the documented limits of the evidence."
                ))

        for number, line in enumerate(lines, 1):
            location = f"{relative}:{number}"

            if re.search(
                r"\bJoan\s+(?:did\s+not|never)\s+"
                r"(?:sign(?:ed)?(?:\s+or\s+mark(?:ed)?)?|mark(?:ed)?)\s+"
                r"(?:the\s+)?deed\b",
                line,
                re.IGNORECASE,
            ):
                findings.append(finding(
                    "FACT-001", "REVIEW", location,
                    "Wording makes an unqualified claim that Joan did not "
                    "sign or mark the deed.",
                    "Compare the wording with the examined original image "
                    "and the archive's paleographic limits. Prefer a "
                    "qualified description of what is visible; do not "
                    "automatically rewrite the public page."
                ))

            if IDENTITY_ASSERTION_RE.search(line):
                findings.append(finding(
                    "ID-001", "FAIL", location,
                    "Text directly assigns Joan Greene and Anashuecot "
                    "the same identity.",
                    "Review the exact wording and preserve the unresolved "
                    "identity boundary; do not auto-rewrite it."
                ))

            if KNOWN_HELPER_RE.search(line):
                findings.append(finding(
                    "PRIV-001", "REVIEW", location,
                    "A name listed in the manual confidentiality checklist "
                    "appears on a public page.",
                    "Verify consent and the permitted disclosure level."
                ))

            for match in EMAIL_RE.finditer(line):
                email = match.group(0)
                if email.lower() not in ALLOWED_INSTITUTIONAL_EMAILS:
                    findings.append(finding(
                        "PRIV-002", "REVIEW", location,
                        f"Possible email address found: {email}",
                        "Confirm it is an approved institutional contact "
                        "or remove the exposure through an authorized edit."
                    ))

            if PHONE_RE.search(line):
                findings.append(finding(
                    "PRIV-003", "REVIEW", location,
                    "Possible phone number found on a public page.",
                    "Inspect the match and confirm it is permitted to publish."
                ))


    if run_authority_tests:
        for relative in AUTHORITY_TESTS:
            path = root / relative
            if not path.is_file():
                findings.append(finding(
                    "TEST-001", "FAIL", relative,
                    "Required authority regression test is missing.",
                    "Restore the test or explicitly revise the audit contract."
                ))
                continue

            try:
                result = subprocess.run(
                    [sys.executable, str(path)],
                    cwd=str(root),
                    capture_output=True,
                    text=True,
                    timeout=120,
                    check=False,
                )
                if result.returncode == 0:
                    findings.append(finding(
                        "TEST-002", "PASS", relative,
                        "Authority regression test exited successfully. "
                        "This does not certify historical truth.",
                        "Retain the test and review its coverage when rules change."
                    ))
                else:
                    details = (result.stdout + "\n" + result.stderr).strip()
                    findings.append(finding(
                        "TEST-003", "FAIL", relative,
                        "Authority regression test failed: "
                        + details[-1600:],
                        "Investigate the failure before relying on this audit."
                    ))
            except (OSError, subprocess.TimeoutExpired) as error:
                findings.append(finding(
                    "TEST-004", "FAIL", relative,
                    f"Authority regression test could not complete: {error}",
                    "Check the runtime and rerun the test."
                ))

    statuses = {item["status"] for item in findings}
    overall = "FAIL" if "FAIL" in statuses else (
        "REVIEW" if "REVIEW" in statuses else "PASS"
    )

    return {
        "schema_version": 1,
        "auditor": "public_steward",
        "mode": "read_only",
        "overall_status": overall,
        "interpretation": (
            "PASS means only that the implemented checks passed. It does not "
            "establish historical truth, consent, CARE-B approval, or "
            "community endorsement."
        ),
        "finding_count": len(findings),
        "counts": {
            status: sum(item["status"] == status for item in findings)
            for status in ("PASS", "REVIEW", "FAIL")
        },
        "findings": findings,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--no-authority-tests",
        action="store_true",
        help="Skip subprocess regression tests (intended for isolated tests).",
    )
    args = parser.parse_args()

    report = audit(args.root, run_authority_tests=not args.no_authority_tests)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if report["overall_status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
