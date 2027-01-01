# Timing and Control: Theory of Operation

One document per schematic sheet, numbered by its page of [timing_and_control.pdf](../timing_and_control.pdf), and nested under its parent sheet. The clock source requirements are in [Packaging §5](../../../../docs/10-physical-design/01-packaging.md#5-clock-source).

Documents without a description are stubs: they have their interface and parts tables, but no theory of operation yet.

- 02\. [Timing](02_timing.md)
  - 03\. [Clock Generation](03_clock_generation.md): MCLK generation, mode selection and power-on reset behavior, and TCLK generation (mode 0)
    - 04\. [Variable Frequency Oscillator](04_variable_frequency_oscillator.md): the variable frequency accumulator (mode 1)
    - 05\. [External Oscillator & Single Cycle Button Inputs](05_external_oscillator_single_cycle_button_input.md): the external input (mode 2) and the single cycle button (mode 3)
  - 06\. [Timing Generator](06_timing_generator.md)
    - 07\. [Timing ROM](07_timing_rom.md): the timing EEPROM and its shadow SRAM, the address source multiplexers, and the TS length and TP width data
    - 08\. [TS & TP Generator](08_ts_tp_generator.md): the CW_VALID window, /WR_PULSE, TP and the TS counter clock, front panel command completion, and last-step detection
      - 09\. [TS & TP Sequencer](09_ts_tp_sequencer.md): the timing mode jumper, the runtime step counter and its decodes, DB_VALID, the setup length comparator, and the TS code counter and decoder
      - 10\. [Console Transaction Timer](10_console_transaction_timer.md): the console transaction step counter and its decodes, and the requirements on FP_CMD_CAPT
- 11\. [Common](11_common.md)
  - 12\. [Power On Reset](12_power_on_reset.md): detection of the +5V rail coming up to operating voltage and of sags and brown-outs, the power-on reset, and the reset synchronizer
  - 13\. [Shadow Copy](13_shadow_copy.md)
    - 14\. [Copy Counter](14_copy_counter.md)
    - 15\. [Copy Timer](15_copy_timer.md)
    - 16\. [Copy Control](16_copy_control.md)
  - 17\. [Debug](17_debug.md)
    - 18\. [Control Debug Mux](18_control_debug_mux.md)
  - 19\. [External Interfaces](19_external_interfaces.md)
    - 20\. [Backplane](20_backplane.md)
    - 21\. [CPU Backplane](21_cpu_backplane.md)
- 22\. [Control](22_control.md)
  - 23\. [Mapping ROM](23_mapping_rom.md)
  - 24\. [Sequencer ROM](24_sequencer_rom.md)
  - 25\. [Datapath ROM](25_datapath_rom.md)
    - 26\. [Datapath Buffering](26_datapath_buffering.md)
    - 27\. [DP ROM - A](27_dp_rom_a.md)
    - 28\. [DP ROM - B](28_dp_rom_b.md)
- 29\. [Misc](29_misc.md)
  - 30\. [Power](30_power.md)
  - 31\. [Unused](31_unused.md)
