"""Checks on a variant report built by the `reports` target.

The caller passes the expected values, read from the variant's `config.txt` and
`parts.cmake`. Nothing here reads the documents, `conf.py` or the build configuration:
the checks look only at the rendered HTML.
"""

import posixpath
import re
from pathlib import Path

# Specs that a feature guards, per component, read from components/<name>/doc/index.md.
FEATURE_GUARDED_SPECS: dict[str, dict[str, list[str]]] = {
    "BLINKING": {
        "components/light_controller": ["SWDD_LC-101", "SWDD_LC-203"],
    },
    "BRIGHTNESS_ADJUSTMENT_ENABLED": {
        "components/light_controller": ["SWDD_LC-204"],
    },
    "BRIGHTNESS_ADJUSTMENT_MANUAL": {
        "components/brightness_controller": ["SWDD_BC-101", "SWDD_BC-201"],
    },
    "BRIGHTNESS_ADJUSTMENT_AUTOMATIC": {
        "components/brightness_controller": ["SWDD_BC-102", "SWDD_BC-203"],
    },
    "AUTO_OFF": {
        "components/power_signal_processing": ["SWDD_PSP-004", "SWDD_PSP-005"],
        "components/auto_off": ["SWDD_AO-110", "SWDD_AO-311"],
    },
}

# Test specs that a feature guards, per component, read from the `.. test::` blocks of the tests.
FEATURE_GUARDED_TESTS: dict[str, dict[str, list[str]]] = {
    "AUTO_OFF": {
        "components/auto_off": [f"TS_AO-{n:03d}" for n in range(1, 8)],
    },
}

# Components whose design page holds one Mermaid diagram that depends on a feature:
# the feature, and a node that only the diagram for the feature switched on has.
FEATURE_DIAGRAMS: dict[str, tuple[str, str]] = {
    "components/power_signal_processing": ("AUTO_OFF", "AutoOffCheck"),
    "components/light_controller": ("BLINKING", "BlinkON"),
}

NEED_ID = re.compile(r'id="(SWDD_[A-Z]+-\d+)"')
TEST_ID = re.compile(r'id="(TS_[A-Z]+-\d+)"')
VARIANT_LINE = re.compile(r"<strong>Variant:</strong>\s*([^<]*?)\s*<")
WRAPPER_LINK = re.compile(r'href="[^"#]*/reports/([^"/#]+)_index\.html')
MERMAID_BLOCK = re.compile(r'<pre\s+class="mermaid">(.*?)</pre>', re.DOTALL)
COMPONENT_PAGE_LINK = re.compile(r'href="(?:\.\./)*([^"#]+)/doc/index\.html')
RAW_TAG = re.compile(r"\{%\s*(?:end)?raw\s*%\}")
ARTICLE_BODY = re.compile(r'<article class="bd-article">(.*?)</article>', re.DOTALL)
TOCTREE_ENTRY = re.compile(r'class="toctree-l1"><a[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', re.DOTALL)
FIRST_HEADING = re.compile(r"<h1>(.*?)</h1>", re.DOTALL)
TAG = re.compile(r"<[^>]+>")
INTEGRATION_TEST_ID = re.compile(r"TS_INT-\d+")
REPO_ROOT = Path(__file__).resolve().parent.parent


def wrapper_page_name(component: str) -> str:
    """spl-core names a component's wrapper page after its path, with `/` replaced by `_`."""
    return component.replace("/", "_")


def built_component_pages(html_dir: Path) -> set[str]:
    """The components whose `<path>/doc/index.html` design page was built."""
    pages = set()
    for page in html_dir.rglob("doc/index.html"):
        relative = page.relative_to(html_dir)
        if relative.parts[0] in ("doc", "build"):
            continue
        pages.add(relative.parent.parent.as_posix())
    return pages


def linked_component_pages(page_html: str) -> set[str]:
    """The components whose `<path>/doc/index.html` design page the article body links, not the prev/next navigation."""
    article = ARTICLE_BODY.search(page_html)
    return {path for path in COMPONENT_PAGE_LINK.findall(article.group(1) if article else page_html) if not path.startswith("..")}


def rendered_pages(html_dir: Path) -> dict[Path, str]:
    """Every rendered HTML page outside `_static`, with its text."""
    return {
        page.relative_to(html_dir): page.read_text(encoding="utf-8", errors="replace")
        for page in html_dir.rglob("*.html")
        if "_static" not in page.relative_to(html_dir).parts
    }


def check_variant_report(
    build_dir: Path,
    variant: str,
    features: dict[str, bool],
    documented_components: list[str],
    documented_integrations: list[str],
) -> None:
    html_dir = Path(build_dir) / "reports" / "html"
    documented = set(documented_components)
    integrations = set(documented_integrations)
    problems: list[str] = []

    # The header names the variant, and only the variant; the timestamp is gone.
    index_html = (html_dir / "index.html").read_text(encoding="utf-8")
    variant_lines = VARIANT_LINE.findall(index_html)
    if variant_lines != [variant]:
        problems.append(f"index.html: expected one 'Variant: {variant}' line, found {variant_lines}")
    if "Timestamp" in index_html:
        problems.append("index.html: still shows a Timestamp")

    # The root page links the integrations chapter in every variant.
    article = ARTICLE_BODY.search(index_html)
    root_article = article.group(1) if article else ""
    if 'href="doc/integrations/index.html"' not in root_article:
        problems.append("index.html: no link to doc/integrations/index.html in the article body")

    # The root page links the chapter "Verification Results". In every variant it lists Test Results, Code Coverage and the
    # two traceability pages; Test Results and Code Coverage each list All Components, All Integrations and Overall.
    if 'href="doc/results/index.html"' not in root_article:
        problems.append("index.html: no link to doc/results/index.html in the article body")
    reports = (Path(build_dir).resolve().relative_to(REPO_ROOT) / "reports").as_posix()
    views = ("All Components", "All Integrations", "Overall")
    expected_entries = {
        "index": [
            ("doc/results/tests.html", "Test Results"),
            ("doc/results/code_coverage.html", "Code Coverage"),
            ("doc/results/traceability_matrix.html", "Requirements Traceability Matrix"),
            ("doc/results/traceability_report.html", "Traceability Report"),
        ],
        "tests": list(zip([f"{reports}/{page}.html" for page in ("components_test_results", "integrations_test_results", "test_results")], views)),
        "code_coverage": list(zip([f"{reports}/{page}.html" for page in ("components_coverage", "integrations_coverage", "overall_coverage")], views)),
    }
    for page, expected in expected_entries.items():
        page_file = html_dir / "doc" / "results" / f"{page}.html"
        if not page_file.is_file():
            problems.append(f"doc/results/{page}.html: not built")
            continue
        page_html = page_file.read_text(encoding="utf-8")
        if page == "index":
            title = FIRST_HEADING.search(page_html)
            if not title or TAG.sub("", title.group(1)).strip().rstrip("#\u00b6").strip() != "Verification Results":
                problems.append("doc/results/index.html: the title is not 'Verification Results'")
        page_article = ARTICLE_BODY.search(page_html)
        entries = [
            (posixpath.normpath(posixpath.join("doc/results", href)), TAG.sub("", entry_title).strip())
            for href, entry_title in TOCTREE_ENTRY.findall(page_article.group(1) if page_article else "")
        ]
        if entries != expected:
            problems.append(f"doc/results/{page}.html: toctree entries differ: expected {expected}, found {entries}")

    # The components index links exactly one wrapper page per documented component.
    components_index = (html_dir / "doc" / "components" / "index.html").read_text(encoding="utf-8")
    linked = set(WRAPPER_LINK.findall(components_index))
    expected_wrappers = {wrapper_page_name(component) for component in documented}
    if linked != expected_wrappers:
        problems.append(
            "doc/components/index.html: wrapper pages differ: "
            f"missing {sorted(expected_wrappers - linked)}, unexpected {sorted(linked - expected_wrappers)}"
        )

    # The integrations index links exactly one wrapper page per documented integration, none in a variant without integrations.
    integrations_page = html_dir / "doc" / "integrations" / "index.html"
    if integrations_page.is_file():
        linked = set(WRAPPER_LINK.findall(integrations_page.read_text(encoding="utf-8")))
        expected_wrappers = {wrapper_page_name(integration) for integration in integrations}
        if linked != expected_wrappers:
            problems.append(
                "doc/integrations/index.html: wrapper pages differ: "
                f"missing {sorted(expected_wrappers - linked)}, unexpected {sorted(linked - expected_wrappers)}"
            )
    else:
        problems.append("doc/integrations/index.html: not built")

    # Each integration has its test spec with at least one test spec id, its test results and its coverage.
    for integration in sorted(integrations):
        report_dir = html_dir / Path(build_dir).resolve().relative_to(REPO_ROOT) / integration / "reports"
        for page in ("unit_test_spec", "unit_test_results", "coverage"):
            if not (report_dir / f"{page}.html").is_file():
                problems.append(f"{integration}: report page {page}.html not built")
        spec_page = report_dir / "unit_test_spec.html"
        if spec_page.is_file() and not TEST_ID.search(spec_page.read_text(encoding="utf-8")):
            problems.append(f"{integration}: the test spec page holds no test spec id")

    # No other component's or integration's design page is built.
    built = built_component_pages(html_dir)
    if built != documented | integrations:
        problems.append(
            f"design pages differ: missing {sorted((documented | integrations) - built)}, unexpected {sorted(built - (documented | integrations))}"
        )

    # A feature-guarded spec is in the report exactly when its feature is on.
    pages = rendered_pages(html_dir)
    need_ids = {need_id for text in pages.values() for need_id in NEED_ID.findall(text)}
    test_ids = {test_id for text in pages.values() for test_id in TEST_ID.findall(text)}

    # No page shows a Jinja raw tag: without a Jinja hook, spl-core must not write them.
    raw_tag_pages = sorted(page.as_posix() for page, text in pages.items() if RAW_TAG.search(text))
    if raw_tag_pages:
        problems.append(f"Jinja raw tags rendered as text in {len(raw_tag_pages)} pages, e.g. {raw_tag_pages[:3]}")
    for feature, specs_per_component in FEATURE_GUARDED_SPECS.items():
        for component, spec_ids in specs_per_component.items():
            expected_present = features[feature] and component in documented
            for spec_id in spec_ids:
                if (spec_id in need_ids) != expected_present:
                    state = "missing" if expected_present else "present"
                    problems.append(f"{spec_id} is {state}, but {feature} is {features[feature]} and {component} documented is {component in documented}")
    for feature, tests_per_component in FEATURE_GUARDED_TESTS.items():
        for component, guarded_test_ids in tests_per_component.items():
            expected_present = features[feature] and component in documented
            for test_id in guarded_test_ids:
                if (test_id in test_ids) != expected_present:
                    state = "missing" if expected_present else "present"
                    problems.append(f"{test_id} is {state}, but {feature} is {features[feature]} and {component} documented is {component in documented}")

    # A design page with a feature-dependent diagram holds exactly one, the matching one.
    for component, (feature, feature_node) in FEATURE_DIAGRAMS.items():
        if component not in documented:
            continue
        page = html_dir / component / "doc" / "index.html"
        diagrams = MERMAID_BLOCK.findall(page.read_text(encoding="utf-8")) if page.is_file() else []
        if len(diagrams) != 1:
            problems.append(f"{component}: expected exactly one Mermaid diagram, found {len(diagrams)}")
        elif (feature_node in diagrams[0]) != features[feature]:
            problems.append(f"{component}: the Mermaid diagram does not match {feature}={features[feature]}")

    # The Traceability Report shows the findings of the schema rules and links the trace graph.
    traceability = html_dir / "doc" / "results" / "traceability_report.html"
    if not traceability.exists() or "rules were not checked" in traceability.read_text(encoding="utf-8"):
        problems.append("doc/results/traceability_report.html: the traceability rules were not checked")
    elif integrations:
        # No integration test spec has a finding, and each verifies a requirement.
        found = sorted(set(INTEGRATION_TEST_ID.findall(traceability.read_text(encoding="utf-8"))))
        if found:
            problems.append(f"doc/results/traceability_report.html: findings for {found}")
    integration_tests = sorted(test_id for test_id in test_ids if test_id.startswith("TS_INT-"))
    if integrations and not integration_tests:
        problems.append("no integration test spec TS_INT- in the report")
    for integration_test in integration_tests:
        found_needs = 0
        for page, text in pages.items():
            need = re.search(rf'<table class="need[^"]*"[^>]*id="{integration_test}">(.*?)</table>', text, re.DOTALL)
            if need and page.name != "unit_test_spec.html":
                found_needs += 1
                verifies = need.group(1).split('class="verifies"', 1)[-1] if 'class="verifies"' in need.group(1) else ""
                verified = re.split(r"<br|</div>|</tr>", verifies, maxsplit=1)[0]
                if not re.search(r"REQ_\d+", verified) or "SWDD_" in verified:
                    problems.append(f"{integration_test}: does not verify only requirements")
        if not found_needs:
            problems.append(f"{integration_test}: its need table, with the verifies links, is on no page")
    if not (html_dir / "trace_graph.html").exists():
        problems.append("trace_graph.html: not written")

    assert not problems, f"Variant report of {variant}:\n" + "\n".join(problems)
