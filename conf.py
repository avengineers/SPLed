# -*- coding: utf-8 -*-
"""Configuration"""
import datetime

from importlib.resources import files
from spl_core.report_generation.spl_sphinx import SplSphinx
from spl_core.report_generation.spl_html_settings import html_theme, html_show_sourcelink, html_theme_options, html_sidebars, html_last_updated_fmt  # noqa: F401

day = datetime.date.today()
# meta data #################################################################

project = "SPLed"
copyright = f"{day.year}, RMT and Friends"
release = f"{day}"

# file handling #############################################################
# @see https://www.sphinx-doc.org/en/master/usage/configuration.html

templates_path = [
    "doc/_tmpl",
]

exclude_patterns = [
    "README.md",
    "build/modules",
    "build/deps",
    ".venv",
    ".git",
    "**/test_results.rst",  # We renamed this file, but nobody deletes it.
    "doc/teamscale-integration.md",  # read on GitHub (```mermaid fences, not MyST {mermaid})
]

# configuration of built-in stuff ###########################################
# @see https://www.sphinx-doc.org/en/master/usage/configuration.html

numfig = True

# html config ###############################################################
# @see https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

# Omit "documentation" in title
html_title = f"{project} {release}"

html_logo = "doc/_figures/SPLED_logo.png"

# Get default SPL extensions and their configurations
extensions = [*SplSphinx.default_extensions, "sphinx_needs_trace"]
extension_configs = SplSphinx.default_extension_configs

# Apply extension-specific configurations
tr_report_template = extension_configs["tr_report_template"]
myst_enable_extensions = extension_configs["myst_enable_extensions"]
source_suffix = extension_configs["source_suffix"]

# Import default SPL sphinx-needs configuration, which also links test cases to their results
needs_from_toml = str(files("spl_core.report_generation").joinpath("ubproject.toml"))

# The document set of this run comes from CMake (SPL_PROJECT_DOCS_INCLUDE_PATTERNS and the
# variant's components, spl-core ADR 0005), the same list ubCode reads.
include_patterns = SplSphinx.get_default_html_context()["build_config"].get("include_patterns", [])

# Traceability rules: sphinx-needs checks them in every build and writes the findings to
# schema_violations.json, which the Traceability Report page (doc/results/traceability_report.md)
# renders. Findings never fail the build.
SPEC = {"local": {"properties": {"type": {"const": "spec"}}}}
TEST = {"local": {"properties": {"type": {"const": "test"}}}}
IMPL = {"local": {"properties": {"type": {"const": "impl"}}}}
REQ = {"local": {"properties": {"type": {"const": "req"}}}}
# A unit test spec tests design specs. A SIL test spec (test/sil) verifies requirements instead.
UNIT_TEST_SPEC = {"properties": {"type": {"const": "test"}, "verifies": {"maxItems": 0}}}
SIL_TEST_SPEC = {"properties": {"type": {"const": "test"}, "verifies": {"minItems": 1}}, "required": ["verifies"]}

needs_schema_definitions = {
    "schemas": [
        {
            # A typo in the title or a test that did not run leaves a test spec without a result.
            "id": "test-results-required",
            "select": {"properties": {"type": {"const": "test"}}},
            "validate": {"local": {"properties": {"results": {"minItems": 1}}, "required": ["results"]}},
        },
        {
            "id": "test-traces-to-spec",
            "select": UNIT_TEST_SPEC,
            "validate": {"network": {"tests": {"items": SPEC, "contains": SPEC, "minContains": 1}}},
        },
        {
            "id": "sil-test-traces-to-req",
            "select": SIL_TEST_SPEC,
            "validate": {"network": {"verifies": {"items": REQ, "contains": REQ, "minContains": 1}}},
        },
        {
            "id": "impl-traces-to-spec",
            "select": {"properties": {"type": {"const": "impl"}}},
            "validate": {"network": {"implements": {"items": SPEC, "contains": SPEC, "minContains": 1}}},
        },
        {
            "id": "spec-is-tested",
            "severity": "warning",
            "select": {"properties": {"type": {"const": "spec"}}},
            "validate": {"network_back": {"tests": {"contains": TEST, "minContains": 1}}},
        },
        {
            "id": "spec-is-implemented",
            "severity": "warning",
            "select": {"properties": {"type": {"const": "spec"}}},
            "validate": {"network_back": {"implements": {"contains": IMPL, "minContains": 1}}},
        },
    ]
}
