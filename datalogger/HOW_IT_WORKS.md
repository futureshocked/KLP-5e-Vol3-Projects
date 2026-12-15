# How the datalogger works

This is the board you redraw in Chapter 3 of *KiCad Like a Pro, 5th edition, Volume 3*: Antmicro's
open-source environment sensor, a USB datalogger with two environmental sensors. The chapter explains
the circuit only as far as you need it to draw the schematic. This document explains how the board
works, block by block, for readers who'd like to know.

The blocks are lettered A to I, as in the chapter, and the reference designators are Antmicro's. Keep
your redraw, or the original schematic, open beside this page as you read.

## The board in brief

The board takes its power and its data from one USB-C cable. A linear regulator makes 3.3 V from the
cable's 5 V. An STM32G474 microcontroller reads two sensors over an I2C bus: the SHT45 measures
temperature and humidity, and the BME280 measures pressure, temperature and humidity. A 1 Mbit FRAM
on the same bus gives the firmware somewhere to keep its readings. The microcontroller talks to the
computer through an FT232R, which turns the USB connection into a serial port, and the same chip can
also program the microcontroller. A coin cell keeps the microcontroller's real-time clock running
while the cable is unplugged.

The two sensors sit on a small island at the edge of the board. The island can be broken off and
connected back to the board by a four-wire cable. Sensors that measure air temperature and humidity
read high when they sit beside parts that warm up, such as a regulator or a microcontroller, and on a
cable they can be placed away from them.

## A: USB-C input and protection

J1 is a USB-C receptacle wired for USB 2.0. It brings in VBUS, the 5 V supply, and the data pair,
D+ and D−.

A USB-C source keeps VBUS switched off until it sees that a device is attached. The device tells it
with a resistor from each of its two CC pins to ground, and R3 and R4 (5.1 kΩ each) are those
resistors. With them in place, a USB-C charger or port switches VBUS on and supplies the default USB
current. A USB-C cable connects only one of the two CC pins, depending on which way round it's
plugged in, so the board needs both resistors.

Every line that comes in from the cable can carry a static discharge from a hand or a cable end. D1
to D4 are ESD9X5.0 diodes: D1 and D2 on VBUS, D3 on CC1 and D4 on CC2. D5, a TPD2E009, protects
the data pair: it's made for high-speed lines and adds only 0.7 pF to each one, so the USB signals
pass through it undisturbed. Each diode conducts a discharge to ground before it reaches the chips.

The connector's metal shield is on its own net, `GNDREF`, and joins the board's ground through FB1, a
ferrite bead, with C2 (100 nF) beside it. The bead and the capacitor let the shield sit at ground for
low frequencies while they stop high-frequency noise on the cable shield from spreading into the
board's ground. R1, a 1 MΩ resistor in the same place, isn't fitted. It's there for a builder who
wants a DC path of high resistance between the shield and ground.

## B: Power

VBUS passes through FB2, another ferrite bead, to become `+5V`. The bead keeps noise made on the
board from travelling back up the cable, and noise on the cable from reaching the board. C4 on VBUS
and C7 and C8 on `+5V` steady the supply either side of the bead.

U2, an AP7375-33SR, is a linear regulator that makes `+3V3` from `+5V`. It can deliver 300 mA. C10
(4.7 µF) is its output capacitor, which the regulator needs to stay stable.

LD1, a green LED with R12 (470 Ω), sits on `+5V` and shows that the board has power. TP9 and TP10 are
test points on `+3V3` and `GND`, for a meter's probes.

The whole board needs much less than this. Chapter 3's power budget puts the worst case at about
46 mA on `+3V3` and about 60 mA on `+5V`, which includes the `+3V3` loads, because a linear regulator
draws from its input the same current that it delivers.

## C: USB-UART and JTAG bridge

U1, the FT232RNQ, converts the USB data pair to a serial port. It runs from `+5V`, with C1 and C3 as
its decoupling. Its own internal 3.3 V regulator output, 3V3OUT, feeds its VCCIO pin, and VCCIO sets
the voltage of the chip's serial and modem pins. So the FT232R runs from 5 V but talks to the
microcontroller at 3.3 V, the voltage the microcontroller expects. C5 and C6 decouple that net. R2
(1 kΩ) holds the chip's reset pin high.

The serial lines reach the microcontroller through R13 and R14, two 0 Ω links. The FT232R's TXD
(transmit) goes to the microcontroller's receive pin, and its RXD to the microcontroller's transmit
pin. R15 and R16, which aren't fitted, connect the same lines the other way round, for firmware
that uses the pins the other way.

The interesting part of this block is the FT232R's six modem lines: DTR#, RTS#, DSR#, DCD#, CTS# and
RI#. On a serial port they'd connect to a modem. Here, through R5 to R10, each one goes to one of the
microcontroller's JTAG pins.

JTAG is a standard interface for programming and debugging a chip through a few dedicated pins: a
clock, a mode-select line, a data input, a data output, and a reset. With a JTAG connection, a
computer can load a program into the microcontroller's flash, stop it, step through it and read its
memory. The STM32 also offers SWD, a two-wire version of the same thing that uses two of the JTAG
pins, which is why two of the board's signals have double names, `SWDIO-JTMS` and `SWCLK-JTCK`.

The FT232R isn't a JTAG adapter, but it has a bit-bang mode. In that mode, its eight serial and modem
lines become general-purpose pins, and software on the computer sets each output high or low and
reads each input. Software that toggles those pins in the right sequence can speak JTAG to the
microcontroller. So the same USB cable that powers the board and carries its serial data can also
program it, and no separate programmer is needed.

R11, not fitted, would connect the FT232R's spare CBUS0 pin to the microcontroller as
`FTDI_USER_PB`, a line the firmware could use for its own purpose.

## D: MCU core

U3 is the STM32G474, an Arm Cortex-M4 microcontroller in a 48-pin package. Its three VDD pins have
their own decoupling capacitors (C9, C11, C12, C15 and C17).

The analogue part of the chip, including its analogue-to-digital converters, has a separate supply
pin, VDDA. It gets `+3V3` through FB3, a ferrite bead, with C19 and C20 on the far side, so that the
digital noise on `+3V3` is filtered before it reaches the analogue circuits. VREF+, the reference
voltage for the converters, has its own two capacitors, C22 and C24.

The chip has two crystals:

1. **Y2, 8 MHz**, with its load capacitors C21 and C23 (10 pF). It's the accurate clock that the
   chip's internal PLL multiplies up to the speed the processor runs at.
2. **Y1, 32.768 kHz**, with C14 and C16 (16 pF). It drives the real-time clock. 32,768 is 2¹⁵, so a
   15-stage binary counter divides it down to exactly one tick a second.

R25 and R18, 1 MΩ and not fitted, can be added across either crystal if it needs help to start.

R19 (100 kΩ) holds the reset line, `NRST`, high, and R24 (100 kΩ) does the same for `JTRST`, the
JTAG reset. The FT232R can pull either one low through its bridge. R20 (0 Ω) links `JTDI` to its pin.

The boot pin needs a closer look. Pin 45 is PB8, which is also BOOT0, the pin the chip reads at reset
to decide whether to run the program in flash or its built-in bootloader. On this board the same pin
is also the I2C clock, through R27, and R29 pulls it up to `+3V3`. With the chip's factory settings, a
high BOOT0 at reset starts the bootloader, and the FT232R's serial port can then load a program. So a
new microcontroller on this board starts the bootloader whenever it's reset with the I2C bus idle,
until the firmware changes the setting in the chip's option bytes. TP8, a test point marked `BOOTSEL`,
lets you reach the pin, and R30, not fitted, would pull it low instead. Chapter 3 discusses this in
more detail.

The I2C bus reaches the microcontroller through R27 and R28 (100 Ω), on PB8 and PB9. R21 to R23, not
fitted, connect the bus to a different set of pins instead, if the firmware needs PB8 and PB9 for
something else.

LD2, a green LED with R17 (470 Ω), hangs off PA5 for the firmware to blink. Driven from a 3.3 V pin it
gets only about 1.4 mA, so it's dim but visible. TP1 to TP6 put a test point on each JTAG signal, so
that you can connect a separate debugger if you need one.

## E: RTC backup

BAT1 holds a CR1225 coin cell, wired straight to the microcontroller's VBAT pin. Inside the STM32, a
power switch connects the real-time clock and its backup registers to VBAT whenever the main supply is
missing. So the clock keeps time while the board is unplugged, and the firmware doesn't need to set it
again at every power-up. The switch is inside the chip, so the cell needs no diode or other part on
the board.

## F: Storage

U4, an MB85RC1MT, is a 1 Mbit FRAM (ferroelectric RAM) on the I2C bus. FRAM keeps its contents
without power, like flash, but it writes as fast as RAM, needs no erase before a write, and lasts for
far more write cycles than flash. That suits a datalogger, which writes a few bytes every time it
takes a reading.

Pins A1 and A2 set the chip's I2C address. R32 and R34 pull both low, which gives address 0x50. R31
and R33, not fitted, pull them high instead, for another address. The write-protect pin, WP, is
pulled up by R26 (1 kΩ), so the memory is protected until the microcontroller drives `FRAM_WP` low to
write. TP7 is on that line.

## G: I2C bus

I2C is a two-wire bus: SCL carries the clock and SDA the data. Each device on the bus can only pull a
line low, so each line needs a resistor that pulls it high when nobody is pulling it low. R37 and R38
(5.1 kΩ) are those pull-ups, one for each line, and they're on the main board, so they serve the
FRAM and the island alike. Each device on the bus has its own address, which is why the FRAM and the
two sensors each have address straps.

J2 is a four-pin JST SH connector that carries the bus and its power to the island: `GND`, `+3V3`,
SDA and SCL. Because the island can be connected by a cable, a hand can touch that cable, so the
connector's lines are protected: D6, a TPD2E009, on SCL and SDA, and D7, an ESD9X5.0, on `+3V3`. C13
decouples `+3V3` at the connector. TP11 and TP12 are test points on SDA and SCL, for an oscilloscope
or a logic analyser.

## H: Sensor island

The island carries the two sensors:

1. **U5, the SHT45**, at I2C address 0x44, measures temperature and relative humidity. It's 1.5 mm
   across.
2. **U6, the BME280**, measures pressure, temperature and humidity. It can talk SPI or I2C. Its CSB
   pin is tied high, which selects I2C, and its SDO pin, pulled low by R36, sets address 0x76. R35,
   not fitted, would pull SDO high and change the address. The BME280's datasheet names its data and
   clock pins SDI and SCK after their SPI roles, which is why the island's labels can look unusual
   beside the I2C names on the rest of the board.

C25 to C28 decouple the sensors. J3, D8 and D9 repeat J2, D6 and D7 on the island's side of the cable,
so the island is protected when it's on its own.

## I: Mechanical

MP1 to MP3 are mounting holes for M2.5 screws. N1 and N2 are Antmicro's logos, which Chapter 3 leaves
out of the redraw.

## The options a builder can choose

Thirteen parts are marked DNP ("do not populate"). They have footprints but aren't fitted, and each
gives a builder an option without a new board:

| Parts | Fit them to |
|---|---|
| R15, R16 | Cross the serial lines |
| R21, R22, R23 | Move the I2C bus to other microcontroller pins |
| R31, R33 | Change the FRAM's address |
| R35 | Change the BME280's address |
| R30 | Pull the boot pin low |
| R11 | Connect the FT232R's CBUS0 to the microcontroller |
| R1, R18, R25 | Add 1 MΩ across the shield or a crystal |
