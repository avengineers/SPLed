# SIL Tests

## Introduction

The SIL tests run the variant's production code on the host, with simulated keys, LED and time.
Each test checks a requirement from what a user sees: it presses keys and reads the LED.
The unit tests check the design specs of one component, so the two levels complement each other.

- `test/sil/CMakeLists.txt` builds the production sources as a shared library in the `test` build kit.
  It leaves out `main`, `os`, `keyboard_interface` and `console_interface`, which use the host.
- `test/sil/src/sil_io.c` replaces them. One call of `sil_step()` runs the task once and advances
  the time by `CONFIG_OS_TASK_PERIOD`, so a test of ten seconds runs in milliseconds.
- `test/sil/scenarios/sil_spled.py` holds the pytest scenarios. They read the expected values from
  the variant's KConfig features.

A SIL test spec links the requirements it checks with `:verifies:`. A unit test spec links design
specs with `:tests:`.

The SIL tests do not check the parts they replace: the real-time task period (REQ_61, REQ_62) and the
terminal I/O.

## Test Specification

```{test} test_power_button_toggles_light
:id: TS_SIL-001
:verifies: REQ_38, REQ_42
:results: [[links_from_filter("type == 'testcase' and search('^test_power_button_toggles_light$', case)")]]

A press of the power button switches the light on, and a second press switches it off.
```

```{test} test_short_press_is_ignored
:id: TS_SIL-002
:verifies: REQ_36
:results: [[links_from_filter("type == 'testcase' and search('^test_short_press_is_ignored$', case)")]]

A press of two task periods, shorter than the debounce period, leaves the light off.
```

```{test} test_auto_off_after_inactivity
:id: TS_SIL-003
:verifies: REQ_39
:results: [[links_from_filter("type == 'testcase' and search('^test_auto_off_after_inactivity$', case)")]]

The light is still on one second before the auto off period ends, and off when it ends. Runs only in variants with `AUTO_OFF`.
```

```{test} test_activity_restarts_auto_off_timer
:id: TS_SIL-004
:verifies: REQ_40
:results: [[links_from_filter("type == 'testcase' and search('^test_activity_restarts_auto_off_timer$', case)")]]

A press of the Up key one second before the auto off period ends keeps the light on for another period. Runs only in variants with `AUTO_OFF`.
```

```{test} test_up_key_raises_brightness
:id: TS_SIL-005
:verifies: REQ_47, REQ_50
:results: [[links_from_filter("type == 'testcase' and search('^test_up_key_raises_brightness$', case)")]]

Holding the Up key for one second makes the light brighter. Runs only in variants with `BRIGHTNESS_ADJUSTMENT_MANUAL`.
```
