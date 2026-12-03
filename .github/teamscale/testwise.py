"""Testwise coverage for Teamscale (Test Impact Analysis).

Runs every CTest test of one variant's test build ON ITS OWN, wiping all .gcda files before each
test, and records which lines that single test executed. Writes Teamscale's TESTWISE_COVERAGE
JSON format (one report per variant).

Test uniform paths: <Variant>/<component>/<CTest name>, e.g.
    Disco/light_controller/BlinkPeriodTests/BlinkPeriodTest.CalculatesCorrectBlinkPeriod/Out of range

Usage (from the repo root, after `build.sh --build --build-kit test --variant <V>`):
    python .github/teamscale/testwise.py --variant Disco --build-dir build/Disco/test/Debug \
        --output build/teamscale/testwise-Disco.json

Exit code 1 if any test failed (the report is written anyway).
"""

import argparse
import json
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

# Only product code counts as covered; tests, mocks and generated files are not part of the
# Teamscale project (it analyzes components/**.c|h, excluding test/ and mock*/).
GCOVR_FILTERS = ["--filter", r"components/.*/src/", "--exclude", r".*/test/", "--exclude", r"build/"]


def ctest_tests(build_dir: Path) -> list[dict]:
    out = subprocess.run(
        ["ctest", "--test-dir", str(build_dir), "--show-only=json-v1"],
        check=True, capture_output=True, text=True,
    ).stdout
    return json.loads(out)["tests"]


def component_of(test: dict, build_dir: Path) -> str:
    """Name of the component whose test executable runs this test (its binary dir)."""
    exe = Path(test["command"][0]).resolve()
    rel = exe.parent.relative_to(build_dir.resolve())
    return rel.name  # components/light_controller -> light_controller, test/spled_integration -> spled_integration


def wipe_gcda(build_dir: Path) -> None:
    for f in build_dir.rglob("*.gcda"):
        f.unlink()


def run_one(build_dir: Path, index: int) -> tuple[str, float, str]:
    """Run test number `index` (1-based, CTest order). Returns (result, seconds, message)."""
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        start = time.monotonic()
        proc = subprocess.run(
            ["ctest", "--test-dir", str(build_dir), "-I", f"{index},{index}", "--output-junit", str(junit)],
            capture_output=True, text=True,
        )
        duration = time.monotonic() - start
        status, message = ("run" if proc.returncode == 0 else "fail"), ""
        if junit.exists():
            case = ET.parse(junit).getroot().find(".//testcase")
            if case is not None:
                status = case.get("status", status)
                duration = float(case.get("time") or duration)
                failure = case.find("failure")
                if failure is not None:
                    message = (failure.get("message") or "") + "\n" + (case.findtext("system-out") or "")
    result = {"run": "PASSED", "fail": "FAILURE", "disabled": "SKIPPED", "notrun": "SKIPPED"}.get(status, "ERROR")
    return result, duration, message.strip()[-4000:]


def covered_lines(build_dir: Path, repo: Path) -> dict[str, list[int]]:
    """Lines with hits > 0 per repo-relative file, from the .gcda files the last test left behind."""
    with tempfile.NamedTemporaryFile(suffix=".json") as tmp:
        subprocess.run(
            ["gcovr", "--root", str(repo), *GCOVR_FILTERS, "--json", "--output", tmp.name, str(build_dir)],
            check=True, capture_output=True, text=True,
        )
        data = json.load(open(tmp.name))
    lines: dict[str, list[int]] = {}
    for f in data["files"]:
        hit = sorted({ln["line_number"] for ln in f["lines"] if ln["count"] > 0})
        if hit:
            lines[f["file"]] = hit
    return lines


def ranges(numbers: list[int]) -> str:
    """[1,2,3,7,9,10] -> '1-3,7,9-10' (Teamscale's coveredLines syntax)."""
    out, start, prev = [], None, None
    for n in numbers:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append(f"{start}-{prev}" if start != prev else str(start))
            start = prev = n
    if start is not None:
        out.append(f"{start}-{prev}" if start != prev else str(start))
    return ",".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--variant", required=True, help="variant name, e.g. Disco or Base/Dev")
    ap.add_argument("--build-dir", required=True, type=Path)
    ap.add_argument("--repo", default=Path("."), type=Path)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    repo = args.repo.resolve()

    tests, failed = [], 0
    for index, test in enumerate(ctest_tests(args.build_dir), start=1):
        component = component_of(test, args.build_dir)
        wipe_gcda(args.build_dir)
        result, duration, message = run_one(args.build_dir, index)
        failed += result in ("FAILURE", "ERROR")
        by_dir: dict[str, list[dict]] = {}
        for file, hit in covered_lines(args.build_dir, repo).items():
            directory, _, name = file.rpartition("/")
            by_dir.setdefault(directory, []).append({"fileName": name, "coveredLines": ranges(hit)})
        tests.append({
            "uniformPath": f"{args.variant}/{component}/{test['name']}",
            "sourcePath": None,
            "content": None,
            "duration": round(duration, 4),
            "result": result,
            "message": message or None,
            "paths": [{"path": d, "files": fs} for d, fs in sorted(by_dir.items())],
        })
        print(f"{result:8} {duration:7.3f}s {len(by_dir):3} dirs  {tests[-1]['uniformPath']}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    # partial=false: this is the complete test list of the variant (tests missing next time were removed).
    json.dump({"partial": False, "tests": tests}, open(args.output, "w"), indent=1)
    print(f"{len(tests)} tests, {failed} failed -> {args.output}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
