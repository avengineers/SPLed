#ifndef BRIGHTNESS_CONTROLLER_H
#define BRIGHTNESS_CONTROLLER_H

#include "rte.h"

#ifdef CONFIG_BRIGHTNESS_ADJUSTMENT_AUTOMATIC

/**
 * @rst
 * .. impl:: Adjustment Period in Ticks
 *    :id: SWIMPL_BC-005
 *    :implements: SWDD_BC-300
 * @endrst
 */
#define BRIGHTNESS_PERIOD_TICKS ((uint32_t)((CONFIG_BRIGHTNESS_ADJUSTMENT_PERIOD * 1000) / CONFIG_OS_TASK_PERIOD))

/**
 * @rst
 * .. impl:: Tick Count Type
 *    :id: SWIMPL_BC-006
 *    :implements: SWDD_BC-301
 * @endrst
 */
typedef uint32_t BrightnessTicks;

/**
 * @rst
 * .. impl:: Ramp Phase
 *    :id: SWIMPL_BC-007
 *    :implements: SWDD_BC-302
 * @endrst
 */
typedef enum
{
    BRIGHTNESS_RAMP_UP,
    BRIGHTNESS_RAMP_DOWN
} BrightnessRampPhase;

/**
 * @rst
 * .. impl:: Adjustment State
 *    :id: SWIMPL_BC-008
 *    :implements: SWDD_BC-303
 * @endrst
 */
typedef struct
{
    BrightnessTicks ticksCounter;
    const BrightnessTicks period;
    const BrightnessTicks halfPeriod;
    const brightness_t maxBrightness;
    const brightness_t minBrightness;
} BrightnessAdjustmentData;

#endif /* CONFIG_BRIGHTNESS_ADJUSTMENT_AUTOMATIC */

void brightnessController(void);

#endif /* BRIGHTNESS_CONTROLLER_H */
