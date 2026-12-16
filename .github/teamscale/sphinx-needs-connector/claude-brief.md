# Brief for the Claude session on the Teamscale development instance

Paste or reference this file to start the session. It is the task description; the specification is
`ticket.md`, the test data is `fixtures/`.

## Task

Implement Sphinx-Needs as a source of spec items for Teamscale's Requirements Tracing, as specified in
`ticket.md`. Start with §1 (upload format `SPHINX_NEEDS_JSON`); §2 (connector
from path/URL) and §4 (transitive tracing over `refines`) come after §1 works and are reviewed, each as its
own change. §3 is configuration of existing features: verify it, don't build it.

## Inputs

- `ticket.md`: background (how SPLed uses Sphinx-Needs), scope, acceptance criteria.
- `fixtures/<Variant>/needs.json`: real Sphinx-Needs output of SPLed `develop` f56f10b for the
  variants `Base-Dev`, `Disco`, `IDEA-Sloemada`, `Sleep`, `Spa`. Items are in `versions[""].needs`.
  Copy what the tests need into the Teamscale test data; keep the files unchanged so the numbers in the
  ticket stay checkable.

## How to work

1. **Read before writing.** Find how the existing `REQUIREMENTS_CSV` upload is implemented
   (`SpecItemCsvReportParser`, `ExternalAnalysisImportInfoSpecItems`, the `-csv-spec-items-` pseudo connector)
   and how spec items, their link roles and partitions are stored and shown. Reuse that path; the new parser
   should produce the same spec item model.
2. **Report back before implementing** with: the classes you will touch or add, how partitions/variants map
   onto spec items (the ticket wants a union with a `variants` field; say if the model can't hold that and
   what you propose instead), and any acceptance criterion that conflicts with how Teamscale works.
3. **Tests first, from the fixtures**: parser test (counts per variant: 19 requirements with content,
   18/25/42/42/29 specs; heading items skipped; `refines` → parent link; `SWARCH_001` ignored), then the
   upload/partition behaviour (acceptance criteria 1–4, 7).
4. **Nothing SPLed-specific in code**: need types, link names and ID prefixes come from options with
   spl-core/Sphinx-Needs defaults. Strip the `.. raw:: html` wrapper and HTML from `content` generically.
5. Follow the Teamscale repository's own conventions (build, tests, changelog, docs page next to the
   other requirements tools in `reference/supported-technologies/requirements-management-tools`, upload
   format sample in `reference/upload-formats-and-samples`).

## Done when

- Acceptance criteria 1–4 and 7 pass as automated tests; 5 is checked manually on a project with the
  SPLed repository and the fixtures uploaded into `Requirements <Variant>` partitions.
- A short summary lists what was built, what was left for §2/§4, and open questions.

## Ask, don't guess

- Whether partitions are the right carrier for variants in the spec item model.
- Naming of the format, the options, and the `variants` field in the UI.
- Anything that would change existing connectors or the CSV upload's behaviour.
