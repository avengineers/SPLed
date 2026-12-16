"""Variant selection for pull requests with Teamscale Test Impact Analysis (TIA).

Decides which variants a PR needs to build and test, and explains why, from
  1. Teamscale's impacted tests (tests whose covered methods the PR changes; one Teamscale
     partition "Unit Tests <Variant>" per variant, test names <Variant>/<component>/<test>), and
  2. path rules for what TIA cannot see (configs, build files, test code, untested code).
On any problem with Teamscale every variant is selected: the fallback is "run all", never "run none".

    tia_select.py select --base <sha> --head <sha> --coverage-dir <dir> --output selection.json [--all REASON]
    tia_select.py report --selection selection.json --timings timings.json \\
        [--baseline-timings develop-timings.json] --summary summary.md --comment comment.md

--coverage-dir holds the latest develop testwise reports (testwise-<Variant>.json, artifact
'teamscale-testwise'); they tell which variants' tests cover a changed file at all.
Teamscale access: env TEAMSCALE_URL, TEAMSCALE_USER, TEAMSCALE_ACCESS_KEY, TEAMSCALE_PROJECT.
"""

import argparse
import base64
import fnmatch
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# Changes that cannot affect any unit test (no variant needed).
DOC_PATTERNS = ["*.md", "*.rst", "doc/*", "docs/*", "components/*/doc/*", "conf.py", "LICENSE",
                ".vscode/*", "*.png", "*.svg", "*.drawio"]
MARKER = "<!-- teamscale-tia-selection -->"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def match(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(path, p) or fnmatch.fnmatch(Path(path).name, p) for p in patterns)


def variants() -> dict[str, set[str]]:
    """Variant name (e.g. Base/Dev) -> components it builds (from parts.cmake)."""
    out = {}
    for cfg in sorted(Path("variants").rglob("config.cmake")):
        name = cfg.parent.relative_to("variants").as_posix()
        parts = cfg.parent / "parts.cmake"
        text = parts.read_text() if parts.exists() else ""
        out[name] = set(re.findall(r"spl_add_component\(\s*(components/[\w/]+?)\s*\)", text))
    return out


def component_of(path: str, comps: set[str]) -> str | None:
    best = None
    for c in comps:
        if path.startswith(c + "/") and (best is None or len(c) > len(best)):
            best = c
    return best


def partition_variant(partition: str, names: list[str]) -> str | None:
    p = partition.removeprefix("Unit Tests ")
    return next((v for v in names if v.replace("/", "-") == p), None)


def covered_files(coverage_dir: Path | None) -> dict[str, set[str]]:
    """Variant (partition spelling, e.g. Base-Dev) -> files any of its tests covers on develop."""
    out: dict[str, set[str]] = {}
    if not coverage_dir:
        return out
    for f in coverage_dir.glob("testwise-*.json"):
        files = out.setdefault(f.stem.removeprefix("testwise-"), set())
        for t in json.load(open(f))["tests"]:
            for p in t["paths"]:
                files.update(f"{p['path']}/{x['fileName']}" for x in p["files"])
    return out


def impacted_tests(base: str, head: str) -> list[dict]:
    """Teamscale's impacted tests for the change base..head. Raises on any problem."""
    url, user, key = (os.environ.get(k, "") for k in ("TEAMSCALE_URL", "TEAMSCALE_USER", "TEAMSCALE_ACCESS_KEY"))
    if not (url and user and key):
        raise RuntimeError("Teamscale URL/user/access key not configured")
    query = urllib.parse.urlencode({"baseline-revision": base, "end-revision": head,
                                    "all-partitions": "true", "ensure-processed": "true"})
    req = urllib.request.Request(
        f"{url.rstrip('/')}/api/projects/{os.environ.get('TEAMSCALE_PROJECT', 'spled')}/impacted-tests?{query}",
        headers={"Accept": "application/json",
                 "Authorization": "Basic " + base64.b64encode(f"{user}:{key}".encode()).decode()})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        reason = "commit not analyzed by Teamscale yet" if e.code == 412 else e.read()[:200].decode(errors="replace")
        raise RuntimeError(f"HTTP {e.code}: " + " ".join(reason.split())) from e


def select(args) -> int:
    all_variants = variants()
    names = list(all_variants)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    base = git("merge-base", args.base, args.head)
    changed = [l for l in git("diff", "--name-only", f"{base}..{args.head}").splitlines() if l]
    covered = covered_files(args.coverage_dir)
    reasons: dict[str, list[str]] = {v: [] for v in names}
    tia: dict[str, list[str]] = {v: [] for v in names}
    ignored, fallback = [], None
    if args.all:  # e.g. develop pushes: full run, the timing baseline for PRs
        reasons = {v: [args.all] for v in names}
        json.dump({"base": base, "head": args.head, "changed": changed, "ignored": [], "fallback": None,
                   "variants": names, "selected": names, "reasons": reasons, "impacted": tia},
                  open(args.output, "w"), indent=1)
        print(f"selected {len(names)}/{len(names)}: all ({args.all})")
        return 0

    def add(vs, why):
        for v in vs:
            if why not in reasons[v]:
                reasons[v].append(why)

    try:
        for t in impacted_tests(base, args.head):
            v = partition_variant(t.get("partition", ""), names)
            if v:
                tia[v].append(t["testName"].removeprefix(v + "/"))
        for v, tests in tia.items():
            if tests:
                add([v], f"TIA: {len(tests)} impacted test{'s' if len(tests) > 1 else ''}")
    except Exception as e:  # noqa: BLE001 - every problem means: run everything
        fallback = f"Teamscale not usable ({e}) - all variants selected"
        add(names, "fallback: no TIA result")

    for path in changed:
        if m := re.match(r"(?:variants|test)/(.+)/[^/]+$", path):
            hit = [v for v in names if m.group(1) == v or m.group(1).startswith(v + "/")]
            if hit:
                add(hit, f"rule: `{path}` belongs to the variant")
                continue
        if match(path, DOC_PATTERNS):
            ignored.append(path)
            continue
        comp = next((c for c in (component_of(path, cs) for cs in all_variants.values()) if c), None)
        if comp:
            users = [v for v in names if comp in all_variants[v]]
            rel = path[len(comp) + 1:]
            if rel.startswith("test/") or rel.startswith("mock"):
                add(users, f"rule: test code of `{comp}` changed")
            elif path.endswith((".c", ".h")):
                # TIA only knows code that tests executed. A changed file that no test of a variant
                # covers (headers, new or untested code) is a blind spot for that variant.
                blind = [v for v in users if path not in covered.get(v.replace("/", "-"), set())]
                add(blind, f"rule: `{path}` has no test coverage in this variant (TIA blind spot)")
            else:
                add(users, f"rule: `{path}` (non-C file of `{comp}`)")
            continue
        # Anything else (KConfig, CMake, build scripts, Python deps, .github, tools, ...) may
        # affect every variant.
        add(names, f"rule: `{path}` may affect every variant")

    selected = [v for v in names if reasons[v]]
    json.dump({"base": base, "head": args.head, "changed": changed, "ignored": ignored,
               "fallback": fallback, "variants": names, "selected": selected,
               "reasons": reasons, "impacted": tia}, open(args.output, "w"), indent=1)
    print(f"selected {len(selected)}/{len(names)}: {' '.join(selected) or '-'}")
    if fallback:
        print(fallback)
    return 0


def fmt(seconds: float | None) -> str:
    return "n/a" if seconds is None else f"{seconds:.0f} s"


def report(args) -> int:
    sel = json.load(open(args.selection))
    tim = json.load(open(args.timings)) if args.timings and Path(args.timings).exists() else {}
    base_t = json.load(open(args.baseline_timings)) if args.baseline_timings and Path(args.baseline_timings).exists() else {}
    setup = tim.get("setup")
    ran = tim.get("variants", {})
    full_v = base_t.get("variants", {})
    n_sel, n_all = len(sel["selected"]), len(sel["variants"])

    lines = [MARKER, f"### Teamscale TIA variant selection: {n_sel} of {n_all} variants built and tested", ""]
    if sel["fallback"]:
        lines += [f"> :warning: {sel['fallback']}", ""]
    lines += ["| Variant | | Why | Build + test |", "|---|---|---|---|"]
    for v in sel["variants"]:
        r = ran.get(v, {})
        if v in sel["selected"]:
            status = ":x: failed" if r.get("result") == "failed" else ":white_check_mark: run"
            why = "<br>".join(sel["reasons"][v])
            took = fmt(r.get("seconds"))
        else:
            status, why = ":fast_forward: skipped", "no impacted tests, no rule"
            took = f"saved ~{fmt(full_v.get(v, {}).get('seconds'))}" if v in full_v else "saved (no develop timing yet)"
        lines.append(f"| `{v}` | {status} | {why} | {took} |")
    lines.append("")

    imp = {v: t for v, t in sel["impacted"].items() if t}
    if imp:
        lines += ["<details><summary>Impacted tests according to Teamscale</summary>", ""]
        for v, tests in imp.items():
            lines += [f"- **{v}**: " + ", ".join(f"`{t}`" for t in tests)]
        lines += ["", "</details>", ""]

    spent = sum(r.get("seconds", 0) for r in ran.values())
    if full_v and setup is not None:
        full = setup + sum(x.get("seconds", 0) for x in full_v.values())
        this = setup + spent
        lines += [f"**Time:** {fmt(this)} for setup + selected variants, vs. ~{fmt(full)} for all variants "
                  f"(develop timings) → **~{fmt(max(full - this, 0))} saved** ({(1 - this / full) * 100:.0f} %)." if full else ""]
        lines += [f"With one CI job per variant (matrix) the selected variants would cost ~{fmt(n_sel * setup + spent)} "
                  f"runner time instead of ~{fmt(n_all * setup + sum(x.get('seconds', 0) for x in full_v.values()))}.", ""]
    if sel["ignored"]:
        lines += [f"Ignored (no effect on tests): {', '.join(f'`{p}`' for p in sel['ignored'])}", ""]
    lines += ["<sub>Showcase: `ci.yml` and the Teamscale testwise workflow still run every test of every variant "
              "on this PR (safety net). Baseline " + sel["base"][:10] + " → " + sel["head"][:10] + ".</sub>"]
    text = "\n".join(lines) + "\n"
    for out in (args.summary, args.comment):
        if out:
            Path(out).write_text(text)
    print(text)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("--base", required=True, help="target branch commit, e.g. origin/develop")
    s.add_argument("--head", required=True, help="PR head commit")
    s.add_argument("--coverage-dir", type=Path)
    s.add_argument("--output", required=True, type=Path)
    s.add_argument("--all", metavar="REASON", help="select every variant without asking Teamscale")
    r = sub.add_parser("report")
    r.add_argument("--selection", required=True)
    r.add_argument("--timings")
    r.add_argument("--baseline-timings")
    r.add_argument("--summary")
    r.add_argument("--comment")
    args = ap.parse_args()
    return select(args) if args.cmd == "select" else report(args)


if __name__ == "__main__":
    sys.exit(main())
