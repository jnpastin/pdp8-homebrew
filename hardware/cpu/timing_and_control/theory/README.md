# Timing and Control: Theory of Operation

One document per schematic sheet of [timing_and_control.pdf](../timing_and_control.pdf). The clock source requirements are in [Packaging §5](../../../../docs/10-physical-design/01-packaging.md#5-clock-source).

1. [Variable Frequency Oscillator](variable_frequency_oscillator.md): the variable frequency accumulator (mode 1)
2. [External Oscillator & Single Cycle Button Inputs](external_oscillator_single_cycle_button_input.md): the external input (mode 2) and the single cycle button (mode 3)
3. [Clock Generation](clock_generation.md): MCLK generation, mode selection and power-on reset behavior, and TCLK generation (mode 0)
4. [Supply Supervisor](supply_supervisor.md): detection of the +5V rail coming up to operating voltage, and of sags and brown-outs

