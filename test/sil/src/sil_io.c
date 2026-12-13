/**
 * @file sil_io.c
 * @brief Simulated I/O for the SIL tests.
 *
 * Replaces the parts of the production build that touch the host:
 * - os.c and main.c run the real-time loop, so sil_step() runs the task instead and counts time.
 * - keyboard_interface.c reads the terminal, so the keys come from a table that the test sets.
 * - console_interface.c prints the LED, so the LED value is stored for the test to read.
 */
#include "autoconf.h"
#include "rte.h"
#include "spled.h"

#define SIL_KEY_COUNT 256u

static bool_t silKeys[SIL_KEY_COUNT];
static uint64_t silTimeMs = 0u;
static RGBColor silLed = {0u, 0u, 0u};

void sil_set_key(int32_t keyCode, bool_t pressed)
{
    silKeys[(uint32_t)keyCode % SIL_KEY_COUNT] = pressed;
}

/* Runs the task the given number of times. Each run advances the time by one task period. */
void sil_step(uint32_t taskRuns)
{
    for (uint32_t i = 0u; i < taskRuns; i++)
    {
        spled();
        silTimeMs += (uint64_t)CONFIG_OS_TASK_PERIOD;
    }
}

uint64_t sil_time_ms(void)
{
    return silTimeMs;
}

uint32_t sil_task_period_ms(void)
{
    return (uint32_t)CONFIG_OS_TASK_PERIOD;
}

/* @return the LED color as 0xRRGGBB. */
uint32_t sil_led_rgb(void)
{
    return ((uint32_t)silLed.rgbRedValue << 16) | ((uint32_t)silLed.rgbGreenValue << 8) | (uint32_t)silLed.rgbBlueValue;
}

bool_t KeyboardInterfaceIsKeyPressed(int32_t keyCode)
{
    return silKeys[(uint32_t)keyCode % SIL_KEY_COUNT];
}

void KeyboardInterfaceCleanup(void)
{
}

void consoleInterface(void)
{
    RteGetLightValue(&silLed);
}
