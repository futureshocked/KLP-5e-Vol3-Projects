# KLP-5e-Vol3-Datalogger

The MCU datalogger from *KiCad Like a Pro*, 5th edition, Volume 3, by Tech Explorations
(<https://techexplorations.com>).

## Source and licence

This design is derived from Antmicro's Environment Sensor,
<https://github.com/antmicro/environment-sensor>, at commit
`c8761240928e3aeb25eb5d77977b3b764567f9e0`. Copyright (c) 2022-2025 Antmicro. Licensed under the
Apache License, Version 2.0; see `LICENSE`.

## What changed

The schematic was redrawn in KiCad 10 as a root sheet and six child sheets, using KiCad's standard
library and a small project library. Parts that can no longer be bought were replaced, and the
Antmicro and OSHW logos were removed. Volume 3, Chapter 3 describes every change.

Rev B adds a seventh child sheet, `radio`, with an ESP32-C6 module, a 1 A regulator, and a board
16 mm longer. Volume 3, Chapter 10 describes it.

## Sensor island cable

Use a cable up to 200 mm at 400 kHz between the main board (J2) and the sensor island (J3). For a
longer cable, change R37 and R38 from 5.1 kΩ to 2.2 kΩ, or run the I2C bus at 100 kHz. Volume 3,
Chapter 4 shows where the limit comes from.
