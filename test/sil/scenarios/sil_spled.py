"""SIL scenarios of the requirements in doc/sw_requirements. The test specs in test/sil/doc/index.md link them.

Each scenario checks what a user sees: the keys are the input and the LED is the output.
The scenarios read the expected values from the variant's KConfig features.
"""

import pytest

from spled_sil import CONTROL_KEY_UP, POWER_BUTTON_KEY, Spled, load_features

FEATURES = load_features()


@pytest.fixture
def spled(tmp_path) -> Spled:
    return Spled(tmp_path)


def brightness(rgb: int) -> int:
    """@return the sum of the color channels, which grows with the brightness of the same color."""
    return (rgb >> 16) + ((rgb >> 8) & 0xFF) + (rgb & 0xFF)


def test_power_button_toggles_light(spled: Spled) -> None:
    """REQ_38, REQ_42: a press toggles the power state, and the light follows it."""
    assert spled.led == 0, "the light is on before the first press"
    spled.press(POWER_BUTTON_KEY)
    assert spled.led != 0, "the light stays off after a press"
    spled.press(POWER_BUTTON_KEY)
    assert spled.led == 0, "the light stays on after a second press"


def test_short_press_is_ignored(spled: Spled) -> None:
    """REQ_36: a press shorter than the debounce period does not switch the light."""
    spled.press(POWER_BUTTON_KEY, hold_ms=spled.task_period_ms * 2)
    assert spled.led == 0, "a press of two task periods switched the light on"


@pytest.mark.skipif(not FEATURES.get("AUTO_OFF"), reason="the variant has no auto off")
def test_auto_off_after_inactivity(spled: Spled) -> None:
    """REQ_39: the light turns off after the configured period without user activity."""
    period_ms = FEATURES["AUTO_OFF_PERIOD_SECONDS"] * 1000
    spled.press(POWER_BUTTON_KEY)
    spled.run_ms(period_ms - 1000)
    assert spled.led != 0, "the light turned off before the auto off period"
    spled.run_ms(1000)
    assert spled.led == 0, "the light is still on after the auto off period"


@pytest.mark.skipif(not FEATURES.get("AUTO_OFF"), reason="the variant has no auto off")
def test_activity_restarts_auto_off_timer(spled: Spled) -> None:
    """REQ_40: a press of the Up key restarts the auto off period."""
    period_ms = FEATURES["AUTO_OFF_PERIOD_SECONDS"] * 1000
    spled.press(POWER_BUTTON_KEY)
    spled.run_ms(period_ms - 1000)
    spled.press(CONTROL_KEY_UP)
    spled.run_ms(period_ms - 1000)
    assert spled.led != 0, "the Up key did not restart the auto off period"


@pytest.mark.skipif(not FEATURES.get("BRIGHTNESS_ADJUSTMENT_MANUAL"), reason="the variant has no manual brightness")
def test_up_key_raises_brightness(spled: Spled) -> None:
    """REQ_47, REQ_50: holding the Up key raises the knob value, and the light gets brighter."""
    spled.press(POWER_BUTTON_KEY)
    before = spled.led
    spled.hold(CONTROL_KEY_UP, 1000)
    spled.run_ms(spled.task_period_ms)
    assert brightness(spled.led) > brightness(before), f"LED {spled.led:06x} is not brighter than {before:06x}"
