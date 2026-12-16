"""Driver for the SIL library that test/sil/CMakeLists.txt builds from the variant's production code."""

import ctypes
import json
import os
import shutil
from pathlib import Path

POWER_BUTTON_KEY = ord("P")
CONTROL_KEY_UP = 0x26
CONTROL_KEY_DOWN = 0x28

# Long enough for the debouncing of the power button (POWER_BUTTON_PRESS_DEBOUNCE task runs).
DEFAULT_HOLD_MS = 200


def load_features() -> dict:
    """@return the KConfig features of the variant, keyed by name without the CONFIG_ prefix."""
    features = json.loads(Path(os.environ["SPLED_SIL_AUTOCONF_JSON"]).read_text())["features"]
    return {name.removeprefix("CONFIG_"): value for name, value in features.items()}


class Spled:
    """One instance of the production code, with its own static variables."""

    def __init__(self, work_dir: Path) -> None:
        # dlopen returns the image it already loaded for a path, so each instance loads its own copy.
        library = Path(os.environ["SPLED_SIL_LIBRARY"])
        copy = work_dir / library.name
        shutil.copy(library, copy)
        self._lib = ctypes.CDLL(str(copy))
        self._lib.sil_set_key.argtypes = [ctypes.c_int32, ctypes.c_bool]
        self._lib.sil_step.argtypes = [ctypes.c_uint32]
        self._lib.sil_time_ms.restype = ctypes.c_uint64
        self._lib.sil_task_period_ms.restype = ctypes.c_uint32
        self._lib.sil_led_rgb.restype = ctypes.c_uint32

    @property
    def task_period_ms(self) -> int:
        return self._lib.sil_task_period_ms()

    @property
    def time_ms(self) -> int:
        return self._lib.sil_time_ms()

    @property
    def led(self) -> int:
        """@return the LED color as 0xRRGGBB, 0 when the light is off."""
        return self._lib.sil_led_rgb()

    def run_ms(self, duration_ms: int) -> None:
        self._lib.sil_step(duration_ms // self.task_period_ms)

    def hold(self, key: int, duration_ms: int) -> None:
        self._lib.sil_set_key(key, True)
        self.run_ms(duration_ms)
        self._lib.sil_set_key(key, False)

    def press(self, key: int, hold_ms: int = DEFAULT_HOLD_MS) -> None:
        """Presses the key, then waits until the release is debounced."""
        self.hold(key, hold_ms)
        self.run_ms(DEFAULT_HOLD_MS)
