# Software Detailed Design

## Introduction

The Brightness Controller is responsible for adjusting the brightness of the LED.

## Design Considerations

```{spec} Brightness Value
:id: SWDD_BC-100
:refines: SWARCH_001, REQ_46

The brightness of the light is represented by an integer value from 0 up to 255.
```

:::{if} var.features.BRIGHTNESS_ADJUSTMENT_MANUAL
```{spec} Manual Brightness Adjustment
:id: SWDD_BC-101
:refines: SWARCH_001, REQ_47
The brightness of the light is adjustable by an external input (main knob value in percentage).
```
:::

:::{if} var.features.BRIGHTNESS_ADJUSTMENT_AUTOMATIC
```{spec} Automatic Brightness Adjustment
:id: SWDD_BC-102
:refines: SWARCH_001, REQ_48
The brightness of the light is automatically adjusted based on a given period.
```
:::

## Interfaces

```{spec} Runnable
:id: SWDD_BC-200
:refines: SWARCH_001

The Brightness Controller is be called by its runnable `brightnessController()`.
```

:::{if} var.features.BRIGHTNESS_ADJUSTMENT_MANUAL
```{spec} Main Knob Input
:id: SWDD_BC-201
:refines: SWARCH_001, REQ_47
The Brightness Controller is use the RTE interface `RteGetMainKnobValue()` for manual brightness adjustment.
```
:::

```{spec} Brightness Value Output
:id: SWDD_BC-202
:refines: SWARCH_001, REQ_55

The Brightness Controller is use the RTE interface `RteSetBrightnessValue()` to set the brightness value.
```

:::{if} var.features.BRIGHTNESS_ADJUSTMENT_AUTOMATIC
```{spec} Periodic Dimming Counter Output
:id: SWDD_BC-203
:refines: SWARCH_001, REQ_48
The Brightness Controller is use the RTE interface `RteSetBrightnessAdjustmentCounter()` to set the brightness adjustment counter.
```
:::

:::{if} var.features.BRIGHTNESS_ADJUSTMENT_AUTOMATIC

## Data Types

```{spec} Adjustment Period in Ticks
:id: SWDD_BC-300
:refines: SWARCH_001, REQ_48
The configured adjustment period in seconds is converted once into a number of OS task ticks, the macro `BRIGHTNESS_PERIOD_TICKS`.
```

```{spec} Tick Count Type
:id: SWDD_BC-301
:refines: SWARCH_001, REQ_48
The automatic brightness adjustment counts time in OS task ticks, with the type `BrightnessTicks`.
```

```{spec} Ramp Phase
:id: SWDD_BC-302
:refines: SWARCH_001, REQ_48
In the first half of the period the brightness ramps up, in the second half it ramps down. The enum `BrightnessRampPhase` names the two phases.
```

```{spec} Adjustment State
:id: SWDD_BC-303
:refines: SWARCH_001, REQ_48
The state of the automatic brightness adjustment (tick counter, period, half period, maximum and minimum brightness) is held in the struct `BrightnessAdjustmentData`.
```
:::
