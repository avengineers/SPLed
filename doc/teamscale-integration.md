# Teamscale integration: coverage, Test Gap and Test Impact Analysis

This fork of [avengineers/SPLed](https://github.com/avengineers/SPLed) is connected to a Teamscale
instance. On top of the unchanged upstream CI it adds

- **testwise coverage**: every GoogleTest case runs on its own, so Teamscale knows which test
  covers which lines. That feeds Test Gap Analysis (TGA) and Test Impact Analysis (TIA).
- **TIA variant selection** (showcase): a pull request builds and tests only the variants that its
  change can affect.
- **static analysis + PR feedback**: cppcheck Premium (MISRA C:2025) and clang-tidy run inside
  Teamscale; Teamscale votes on PRs, and badges plus a TIA comment show up on the PR.

> This file is meant to be read on GitHub (it uses GitHub's Mermaid rendering) and is excluded from
> the Sphinx documentation build (`conf.py`).

## Overview

Gray: upstream, unchanged. Blue: added in this fork. Green: Teamscale host (outside GitHub).

```mermaid
flowchart LR
    dev(["Developer<br/>push / pull request"])

    subgraph GH["GitHub · wilhelma/SPLed"]
        direction TB
        subgraph UP["upstream ci.yml (unchanged)"]
            direction TB
            ci_win["Windows job<br/>build.ps1 --selftests"]
            ci_lin["Linux job<br/>build.sh --selftests"]
            ci_dev["DevContainer job<br/>build.sh --selftests"]
            art_ci[/"artifacts_linux etc.<br/>coverage per variant"/]
            ci_lin --> art_ci
        end
        subgraph FORK["added in this fork"]
            direction TB
            tw["teamscale-testwise.yml<br/>each test case on its own<br/>(.github/teamscale/testwise.py)"]
            art_tw[/"teamscale-testwise<br/>TESTWISE_COVERAGE per variant"/]
            sel["teamscale-tia-selection.yml<br/>(.github/teamscale/tia_select.py)"]
            art_tim[/"tia-selection-timings<br/>develop: seconds per variant"/]
            tw --> art_tw
            sel -- "push to develop:<br/>all variants" --> art_tim
        end
        pr["Pull request<br/>vote · badges · TIA comment"]
    end

    subgraph HOST["Teamscale host (VM)"]
        direction TB
        ngrok{{"ngrok tunnel<br/>basic auth, except badges,<br/>logo, impacted-tests"}}
        cron["cron, every 15 min<br/>spled-ci.sh"]
        prod["prod build per variant<br/>(devcontainer image)<br/>compile_commands.json"]
        subgraph TS["Teamscale project 'spled'"]
            direction TB
            part[("partitions<br/>Unit Tests &lt;Variant&gt; ×5<br/>Compilation Database")]
            tga["Test Gap Analysis"]
            tia["Test Impact Analysis"]
            sa["cppcheck Premium<br/>MISRA C:2025 · clang-tidy"]
            vote["merge request vote"]
            part --> tga & tia & sa
            tga & sa --> vote
        end
        cron --> prod --> part
    end

    dev --> UP & FORK
    art_ci -. "no longer ingested" .-> cron
    art_tw -- "download via<br/>GitHub API" --> cron
    cron -- "upload sessions<br/>revision = PR head" --> part
    TS -- "GitHub App teamscale-spled<br/>(polling)" --> pr
    sel -- "GET impacted-tests<br/>(user spled-tia)" --> ngrok --> tia
    art_tim -. "baseline for 'saved'" .-> sel
    sel -- "selection + savings" --> pr

    classDef upstream fill:#eceff1,stroke:#90a4ae,color:#37474f
    classDef fork fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef host fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    classDef artifact fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class ci_win,ci_lin,ci_dev upstream
    class art_ci upstream
    class tw,sel,pr fork
    class art_tw,art_tim artifact
    class ngrok,cron,prod,part,tga,tia,sa,vote host
    style GH fill:#ffffff,stroke:#9e9e9e
    style UP fill:#fafafa,stroke:#b0bec5
    style FORK fill:#f5faff,stroke:#64b5f6
    style HOST fill:#f6fbf6,stroke:#81c784
    style TS fill:#ffffff,stroke:#66bb6a
```

## TIA variant selection

On every pull request into `develop`, `teamscale-tia-selection.yml` decides which variants to build
and test. A variant is selected if Teamscale names an impacted test in it, or if a path rule covers
something TIA cannot see. Whenever Teamscale cannot answer, everything runs.

```mermaid
flowchart TD
    start(["pull_request into develop"]) --> setup["setup as in ci.yml Linux job<br/>bootstrap + build.sh --install (~65-80 s)"]
    setup --> dl["download latest develop artifacts<br/>testwise coverage + timings"]
    dl --> ask{"Teamscale: impacted tests<br/>merge base → PR head"}
    ask -- "HTTP 200" --> tia_ok["variants with impacted tests<br/>(one partition per variant)"]
    ask -- "unreachable · not analyzed yet ·<br/>auth problem" --> all["fallback:<br/>ALL variants"]

    tia_ok --> rules
    subgraph rules["path rules: what TIA cannot see"]
        direction TB
        r1["variants/&lt;V&gt;/** · test/&lt;V&gt;/**<br/>→ V"]
        r2["component test/ or mock*/<br/>→ every variant using it (parts.cmake)"]
        r3["changed .c/.h not covered by any test of V<br/>(develop testwise coverage) → V"]
        r4["docs (*.md, doc/, components/*/doc/)<br/>→ nothing"]
        r5["anything else: KConfig, CMake, build scripts,<br/>Python deps, .github → ALL"]
    end

    rules --> build["build + ctest<br/>only the selected variants"]
    all --> build
    build --> report["job summary + one PR comment<br/>why each variant ran / was skipped,<br/>impacted tests, time saved vs. develop"]

    push(["push to develop"]) --> full["all variants"] --> timings[/"store per-variant timings<br/>(baseline for 'saved')"/]

    classDef fork fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef ts fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    classDef warn fill:#fff3e0,stroke:#fb8c00,color:#e65100
    classDef artifact fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class setup,dl,tia_ok,build,report,full fork
    class ask ts
    class all warn
    class timings artifact
    style rules fill:#f5faff,stroke:#64b5f6
```

`ci.yml` and `teamscale-testwise.yml` still run every test of every variant on each PR. The selection
is a showcase next to them, not a replacement, so a wrong selection cannot hide a failure.

**Timing matters:** Teamscale only reports changes that no later testwise coverage has executed yet.
The selection asks within about two minutes of a push, before the PR's own testwise coverage reaches
Teamscale (ingested every 15 minutes). Re-running the selection on the same commit later finds no
impacted tests.

## What's new compared to upstream

| Where | What | Purpose |
|---|---|---|
| `.github/workflows/ci.yml` | unchanged | upstream CI: Windows, Linux, DevContainer |
| `.github/workflows/teamscale-testwise.yml` | new | test kit per variant, every CTest test case on its own, artifact `teamscale-testwise` |
| `.github/teamscale/testwise.py` | new | runs one test, collects its covered lines with gcovr, writes Teamscale's `TESTWISE_COVERAGE` JSON |
| `.github/workflows/teamscale-tia-selection.yml` | new | PRs: build and test only the selected variants; develop: full run + timings |
| `.github/teamscale/tia_select.py` | new | asks Teamscale for impacted tests, applies the path rules, writes summary and PR comment |
| repo secret `TEAMSCALE_TIA_ACCESS_KEY` | new | Teamscale user `spled-tia`, which may only retrieve test suggestions |
| GitHub App `teamscale-spled` | new | Teamscale reads PRs and writes votes, badges and check runs |
| Teamscale host (VM) | new | Teamscale, the cron job that ingests the testwise artifacts and builds the compilation database, the ngrok tunnel |

Test names in Teamscale are `<Variant>/<component>/<CTest name>`, e.g.
`Spa/brightness_controller/brightness_controller.test_brightness_ramp`; each variant is its own
partition `Unit Tests <Variant>`.

## Results: demo pull requests (snapshot 2026-12-03)

Three standing demo PRs show the range from "one variant" to "nothing to do". They are never merged;
the current numbers are in each PR's TIA comment.

| PR | Change | Variants built + tested | Why | Selection job vs. full run | Matrix (one job per variant) |
|---|---|---|---|---|---|
| [#5](https://github.com/wilhelma/SPLed/pull/5) | division-by-zero guard in `periodicBrightnessAdjustment()` (only compiled with `CONFIG_BRIGHTNESS_ADJUSTMENT_AUTOMATIC`) | **1 of 5**: Spa | TIA: `test_brightness_ramp`, `test_brightness_controller_auto` | 79 s vs. 178 s, **56 % saved** | 79 s vs. 414 s |
| [#6](https://github.com/wilhelma/SPLed/pull/6) | explicit cast in `getRGBColorWithBrightness()` of the shared `light_controller` | **4 of 5**: Disco, IDEA/Sloemada, Sleep, Spa | TIA: 1–3 tests per variant, e.g. `test_light_on_and_off`, Disco's integration test; Base/Dev has no light controller | 146 s vs. 190 s, **23 % saved** | 359 s vs. 474 s |
| [#7](https://github.com/wilhelma/SPLed/pull/7) | one sentence in the light controller docs | **0 of 5** | docs only | 65 s vs. 184 s, **65 % saved** | 0 s vs. 444 s |

"Full run" is the same job's setup time plus the develop timings of all five variants (Base/Dev 21 s,
Disco 22 s, IDEA/Sloemada 27 s, Sleep 26 s, Spa 23 s). The matrix column is the runner time if every
variant had its own CI job, each paying the setup again.

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#b0bec5, #1e88e5"}}}}%%
xychart-beta
    title "Runner time per PR (matrix layout)"
    x-axis ["#5 Spa-only change", "#6 shared component", "#7 docs only"]
    y-axis "seconds" 0 --> 500
    bar [414, 474, 444]
    bar [79, 359, 0]
```

<sub>Gray: all five variants, each in its own job. Blue: only the variants TIA selected.</sub>

### How to read these numbers

- **The savings come from builds, not from tests.** SPLed's 119 unit tests run in well under a second
  together, so selecting tests *within* a variant saves nothing here. What a change can save is the
  build of each variant it cannot affect (about 20–27 s each), and in a matrix layout the setup of
  each of those jobs (about 65–80 s each).
- **In the single job the setup is a fixed cost.** That is why even the docs-only PR #7 takes 65 s,
  and why #6 (4 of 5 variants) saves only 23 %.
- **The matrix numbers are the relevant ones for a real product line**: dozens of variants, one CI
  job each, and slower test levels (SIL, HIL, Simulink model tests), where skipping a variant also
  skips minutes of test time or a hardware slot.
- **The selection is honest about what it cannot see**: variant configs, test code, build files and
  untested code are handled by explicit rules, and any problem with Teamscale runs everything.
