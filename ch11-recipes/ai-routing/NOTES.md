# Routing notes: datalogger

**Result.** KiCad 10.0.9 DRC, zones refilled: 0 errors, 0 warnings, 0 unconnected, schematic parity clean; only the four excluded J1 violations remain. Ground on the back is one piece (805 mm²). The front ground is in 26 pieces, tied to it by vias.

## Order

Steps 1–6 I drew by hand (`scripts/plan.py`). Step 7 is my own rip-up router (`scripts/router.cpp`): those nets compete for space until none conflict, so they have no fixed order between them.

1. **USB pair**: 0.2 mm tracks, 0.2 mm gap, front only, through D5 to U1. The back beneath it is reserved for ground.
2. **CC1/CC2, VBUS, shield (GNDREF), +5 V, regulator output.**
3. **Crystals** (32.768 kHz, then 8 MHz): front only, no vias.
4. **3.3 V trunk and the decoupling** at U3 pins 24, 36 and 48.
5. **Battery link, U1 thermal vias, UART option resistors R13–R16.**
6. **Bridge crossing** and the first tracks on the island, through D8.
7. **Everything else**: ground stubs, I2C, remaining 3.3 V, UART, JTAG, reset, FRAM_WP, LEDs. The back costs 3 to 9 times the front.
8. **Ground zones and stitching vias.** The router then re-routed nets to join pieces of back ground.

## Decisions to know about

- **USB-C second contact row.** D+ joins behind the pads; D− must cross D+, so it has one 1.5 mm hop on the back. This is full-speed USB (12 Mbit/s), so I did not tune impedance.
- **VBUS link under J1.** The two VBUS pads join by a 0.4 mm track behind the contacts, in line with the plastic locating pegs. Only solder mask insulates it from the connector body. **Check this against the GCT drawing.**
- **Shield.** GNDREF meets GND only through FB1, C2 and R1 (not fitted). It crosses under VBUS on the back.
- **Crystals.** The front area around both crystals and their capacitors is reserved for ground, so no other signal runs there. Some slow signals cross the crystal tracks on the back, next to U3.
- **3.3 V.** 0.5 mm from U2, 0.25–0.3 mm past R5–R10 and TP5; no via before U3 pin 48. The branch to U4, the bridge and the island is 0.3 mm with short hops on the back.
- **Reset.** My first good result took NRST past the USB supply parts. I closed that corridor and re-routed. NRST has no capacitor in the schematic.
- **Coin contact.** No vias in the bare battery pad, so nothing can lift the cell. The battery + link runs round it on the back.
- **Sensor island.** SDA, SCL, 3.3 V (front) and GND (back) each cross the left bridge once; the right bridge has no copper. The tracks are narrow to limit heat flow into the sensors. No main-board net goes through the island. I deleted each side in turn and ran DRC: the other side stayed fully connected. The rule area forbids zones here, so island ground is tracks.
- **U5 and U6.** No copper under either sensor apart from their pads on the front. On the back, J3 and its tracks do pass there.
- **Slow signals have many vias.** FTDI RXD has 8 and SWCLK 6. I accepted this to keep the back ground whole.

## Before ordering

- U1 has five open 0.3 mm vias in its thermal pad. Ask the assembler whether to plug them.
- The four J1 exclusions (0.19 mm hole clearance) still need the fab's confirmation, as the project says.
- DRC and plots are the only checks: nothing was simulated or measured.
