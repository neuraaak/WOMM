"""Summarize native command timings from pytest's JUnit report."""

from __future__ import annotations

import os
import sys
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree


def summarize(report: Path) -> str:
    if not report.exists():
        return "## Native test profile\n\nNo JUnit report was produced; inspect the test/watchdog logs.\n"
    # This file is produced by our own pytest invocation in the same CI job.
    root = ElementTree.parse(report).getroot()  # noqa: S314
    totals: dict[str, list[float]] = defaultdict(list)
    cases = list(root.iter("testcase"))
    for prop in root.iter("property"):
        label = prop.get("name", "")
        if label.startswith("native."):
            totals[label.removeprefix("native.")].append(float(prop.get("value", "0")))
    lines = [
        "## Native test profile",
        "",
        "| Stage | Calls | Seconds |",
        "| --- | ---: | ---: |",
    ]
    for label, durations in sorted(totals.items(), key=lambda row: -sum(row[1])):
        lines.append(f"| {label} | {len(durations)} | {sum(durations):.3f} |")
    lines += ["", "| Slowest tests | Seconds |", "| --- | ---: |"]
    for case in sorted(cases, key=lambda case: -float(case.get("time", "0")))[:10]:
        lines.append(f"| {case.get('name', '')} | {float(case.get('time', '0')):.3f} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    summary = summarize(Path(sys.argv[1]))
    print(summary)
    if destination := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(destination).open("a", encoding="utf-8") as output:
            output.write(summary)
