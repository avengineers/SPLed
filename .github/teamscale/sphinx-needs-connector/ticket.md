# Ticket: Sphinx-Needs as a source of spec items for Requirements Tracing

**Type:** feature · **Area:** Requirements Tracing / external uploads / connectors
**Reference project:** SPLed (https://github.com/wilhelma/SPLed, fork of avengineers/SPLed), a C product line
with 5 variants that documents its whole V-model chain in Sphinx-Needs.
**Fixtures:** `fixtures/<Variant>/needs.json` next to this file (real output of SPLed `develop`
f56f10b, one file per variant, 200–315 KB each).

## Goal

Teamscale shall import spec items from [Sphinx-Needs](https://sphinx-needs.readthedocs.io), so that projects
that keep requirements and design in docs-as-code get the Requirements Tracing perspective (spec item list,
code references, verification matrix, spec item metrics in dashboards), like Polarion/Codebeamer users today.

Sphinx-Needs is the de-facto docs-as-code requirements tool in automotive/embedded (used with ubCode,
useblocks' ReqIF bridge "ubconnect", sphinx-test-reports). Every Sphinx-Needs build can write one
`needs.json` with all items and their links; that file is the interface, not the Sphinx sources.

## Current state in Teamscale (2026.x, checked on the installed jars)

- Requirements management connectors exist for Polarion, Jira, Azure DevOps, Codebeamer, GitLab
  (`com.teamscale.index.requirements_tracing.connectors.*`, base class
  `RequirementsManagementToolConnectorDescriptorBase`, enum `ERequirementsManagementTool`).
  Nothing for Sphinx-Needs, ReqIF or DOORS.
- There is an external upload format `REQUIREMENTS_CSV` ("CSV Spec Items",
  `com.teamscale.index.report.parser.SpecItemCsvReportParser`, `ExternalAnalysisImportInfoSpecItems`,
  pseudo connector id `-csv-spec-items-`) with the columns
  `id,subject,assignee,author,description,created,updated,status,closed,url,additional_assignees,linkRoles,linkedRequirements,type,typeAbbreviation,parent,...`.
  **This is the closest prior art; the new format should reuse its import path.**
- Code ↔ spec item links come from the *Specification item ID pattern* (regex on comments,
  `com.teamscale.index.issue_reference.*`, `CodeToSpecItemReferenceMappingSynchronizer`), split into
  production code (Code References tab) and test code (Verification Matrix tab).

## How SPLed uses Sphinx-Needs

Need types and link types come from spl-core (`spl_core/report_generation/ubproject.toml`):

| Type | Where it is written | ID | Links |
|---|---|---|---|
| `req` | DOORS export `doc/ubconnect/input/Demo-SPL.reqifz` → ubconnect → `needimport` | `REQ_<n>` | — |
| `arch` | `doc/software_architecture/index.md` | `SWARCH_001` | `realizes` all requirements |
| `spec` (design) | `components/<c>/doc/index.md`, `{spec}` directive | `SWDD_<ABBR>-<n>` | `refines` `SWARCH_001` and the requirement(s) |
| `impl` | `.. impl::` block in the Doxygen comment of a C function | `SWIMPL_<ABBR>-<n>` | `implements` specs, optionally `fulfills` a requirement |
| `test` (test spec) | `.. test::` block in the comment of a GoogleTest case | `TS_<ABBR>-<n>` | `tests` specs; `results` → `testcase` |
| `testcase` / `testsuite` / `testfile` | sphinx-test-reports, from the JUnit XML of the build | generated | result `passed`/`failed`, duration |

Specs that only some variants have are wrapped in `{if} var.features.<KCONFIG>` blocks, so **every
variant has its own `needs.json`** with a different set of specs, impls and tests.

Example records from `fixtures/Spa/needs.json` (path `versions[""].needs`, shortened):

```json
"REQ_42":      {"type": "req", "title": "Light State Management",
                "content": ".. raw:: html\n\n   <div ...>The light shall be in one of two states: ON or OFF. ...</div>",
                "docname": "doc/sw_requirements/index", "section_name": "Software Requirements",
                "refines_back": ["SWDD_LC-100", "SWDD_LC-201", "SWDD_LC-300"], "fulfills_back": ["SWIMPL_LC-006"]}
"SWDD_LC-100": {"type": "spec", "title": "State Management", "content": "The light can be in one of two states ...",
                "docname": "components/light_controller/doc/index", "lineno": 9,
                "refines": ["REQ_42", "SWARCH_001"], "implements_back": ["SWIMPL_LC-006"], "tests_back": ["TS_LC-005", "TS_LC-006"]}
"TS_LC-006":   {"type": "test", "title": "light_controller.test_light_stays_off",
                "tests": ["SWDD_LC-100", "SWDD_LC-300"], "results": ["TEST_RESULT_components_light_controller_48B_2AC42"]}
```

Link fields: every link type `x` has `x` (outgoing) and `x_back` (incoming) arrays. Link type names,
need type names and ID prefixes are **project configuration** (spl-core's defaults here), not fixed by
Sphinx-Needs: they must be configurable, not hard-coded.

### Numbers (computed from the fixtures)

| | Base/Dev | Disco | IDEA/Sloemada | Sleep | Spa | union |
|---|---|---|---|---|---|---|
| `req` (all) | 45 | 45 | 45 | 45 | 45 | 45 |
| `req` with content ("shall") | 19 | 19 | 19 | 19 | 19 | 19 |
| `spec` | 18 | 25 | 42 | 42 | 29 | 64 |
| `spec` tested / implemented | 17 / 9 | 20 / 12 | 37 / 27 | 37 / 27 | 26 / 16 | |
| `impl` | 2 | 6 | 8 | 8 | 8 | 13 |
| `test` (test specs) | 12 | 12 | 19 | 19 | 11 | 37 |
| `testcase` (results, all passed) | 18 | 21 | 29 | 29 | 17 | 56 |
| real requirements reaching a tested spec or an impl | 0 | 9 | 14 | 14 | 12 | 17 |

- 26 of the 45 `req` items are document headings or empty (e.g. `REQ_3 Scope`, `REQ_37`): ReqIF chapters.
- `REQ_61` (task period) and `REQ_62` (timer resolution) are traced in no variant.
- Base/Dev only builds the example components, whose specs refine no requirement (0 traced is correct).
- No spec exists in all five variants; 64 specs are spread over 1–4 variants each. A spec's `refines`
  links are the same in every variant that has it, but its `tests_back` are not (test specs are
  variant-specific, see acceptance criterion 5).
- Two `.. impl::` blocks in the C sources (`SWIMPL_LC-001` on an enum, `SWIMPL_LC-005` inside a
  function body) are not in any `needs.json`: the Sphinx source extraction misses them. Teamscale's
  comment regex would still find them, which shows why code references should come from the code, not
  from `needs.json`.

## Scope

### 1. Upload format `SPHINX_NEEDS_JSON` (core)

- New `EReportFormat` value; external upload of a Sphinx-Needs `needs.json` (schema of sphinx-needs ≥ 2,
  `versions[<current_version>].needs`), same path as `REQUIREMENTS_CSV`
  (`POST /api/projects/{p}/external-analysis/session/.../report?format=SPHINX_NEEDS_JSON&partition=...`).
- **One partition per variant.** SPLed's CI would upload `needs.json` of variant `Spa` into partition
  `Requirements Spa` at the same revision as its testwise coverage (`Unit Tests Spa`). A later upload
  into the same partition replaces its items.
- Spec items shown in Teamscale = **union over the partitions**, each item with a `variants` field
  (= partitions that contain it), queryable (`variants = Spa`) and usable as a dashboard metric.
- Configurable mapping (project or upload option, sensible defaults for spl-core/sphinx-needs):
  - need types imported as spec items (default here: `req`, `spec`; **not** `impl`, `test`, `testcase`,
    `testsuite`, `testfile`, `arch`),
  - the field holding the hierarchy between imported types (here: `refines`, spec → req) → Teamscale's
    `linkRoles`/`linkedRequirements`,
  - `typeAbbreviation`/`type` from the need type (`R`/Requirement, `S`/Specification),
  - `subject` = `title`, `description` = `content` with the `.. raw:: html` wrapper and HTML stripped,
    `status` = `status` if set.
- Skip items without content and without links (the 26 ReqIF chapter headings), configurable.
- Unknown link targets (e.g. `SWARCH_001` when `arch` is not imported) are ignored, not errors.

### 2. Optional: connector reading `needs.json` from a path or URL

A *Requirements Management Tool* connector `Sphinx-Needs` with an option for the location of
`needs.json` (file in the repository at the analyzed revision, or an HTTP(S) URL such as a published
docs site), polled like the other connectors. Same mapping options as (1); no variant support (one file).
For projects that commit or publish `needs.json`. Lower priority than (1).

### 3. Code and test references (configuration, check that it works)

- No new mechanism: the project sets *Specification item ID pattern* to e.g. `\b(REQ_\d+|SWDD_[A-Z_]+-\d+)\b`.
  The `.. impl::` / `.. test::` blocks are C/C++ comments, so Teamscale links:
  - functions with `:implements: SWDD_LC-102` / `:fulfills: REQ_43` → Code References,
  - GoogleTest cases with `:tests: SWDD_LC-100` → Verification Matrix (needs test code in the project's
    scope; SPLed currently excludes `**/test/**`).
- Test execution: the test spec title equals the CTest name (`light_controller.test_light_stays_off`),
  and Teamscale's testwise test names are `<Variant>/<component>/<CTest name>`
  (`Spa/light_controller/light_controller.test_light_stays_off`). Verify that the Spec Item Details view
  shows the execution of the referencing test from the testwise partitions.

### 4. Transitive tracing (needed for value in SPLed, may be a follow-up)

SPLed's tests and most code reference **design specs**, not requirements (37 test specs → specs; only
8 requirements have a direct `fulfills` from code). A requirement is only "tested" through
`REQ ← refines ← SWDD ← tests ← TS`. Requirements Tracing should be able to roll up code/test references
over the imported hierarchy (configurable link roles), so `REQ_42` counts as tested by `TS_LC-005/006`.
Without this, the verification matrix for requirements stays almost empty.

### Out of scope

- ReqIF/DOORS connector (separate ticket; in SPLed the ReqIF data already arrives through Sphinx-Needs).
- Importing `impl`/`test`/`testcase` needs as spec items (they are code and test results; Teamscale gets
  those from the code and the coverage/test uploads).
- Writing back into Sphinx sources.

### Later extension

- Keep the document structure: import the heading items (`sections`, `section_name`) as parents instead
  of skipping them.

## Acceptance criteria (with the fixtures)

1. Uploading the 5 fixtures into partitions `Requirements <Variant>` of one project yields **83 spec items**
   (19 requirements with content + 64 design specs), with `variants` set correctly
   (e.g. `SWDD_LC-101` "Blinking Behavior" only in `Disco`; `SWDD_LC-100` in all variants except `Base/Dev`).
2. Each design spec shows its parent requirement(s) from `refines` (`SWDD_LC-100` → `REQ_42`);
   `SWARCH_001` links are ignored without error.
3. The 26 heading/empty `req` items are not imported (default), and are imported when the option is off.
4. Re-uploading one variant replaces only that variant's items; deleting the partition removes items that
   no other partition has.
5. With the ID pattern from §3 on the SPLed project (test code included), `SWDD_LC-100` lists its test
   references in the Verification Matrix with their executions from the `Unit Tests <Variant>` partitions,
   **per variant**: in `Spa` `TS_LC-005` (`light_controller.test_brightness_adjustment_automatic`) and
   `TS_LC-006` (`test_light_stays_off`), in `Disco`/`Sleep`/`IDEA/Sloemada` `TS_LC-001` and `TS_LC-006`
   (test specs are variant-specific, too).
6. With transitive tracing (§4), `REQ_61` and `REQ_62` are the only requirements without any code or
   test reference in every variant, and Base/Dev has none traced.
7. Malformed input (no `versions`, unknown need type, dangling link) gives a clear upload error or warning,
   never a partial silent import.

## How to reproduce the fixtures

In SPLed (`./build.sh --install` first), per variant, after
`./build.sh --build --build-kit test --variant <V> --target reports`:

```bash
B=build/<V>/test/Debug
SPHINX_BUILD_CONFIGURATION_FILE=$B/reports/config.json AUTOCONF_JSON_FILE=$B/kconfig/autoconf.json VARIANT=<V> \
  .venv/bin/python -m sphinx -E -b needs -D needs_variant_data_file=$B/reports/variant_data.json . out/<V>
# → out/<V>/needs.json
```

(SPLed's own build only runs the `html` builder; a CI step for the upload would add the `needs`
builder, or set `needs_build_json = True` in `conf.py`.)
