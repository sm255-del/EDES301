# EDES301 Project 2 – Etch-a-Sketch PCB

A printed circuit board for an "Etch-a-Sketch" built around the **PocketBeagle**. Two knobs move a cursor on an SPI color display, two buttons reset the drawing and change the color, and RGB LEDs show the current color. A USB host port is included for expansion.

This board is based on the Option 2 system block diagram from `EDES301_project_02.pptx` and was designed in **KiCad 10**.

![Top](docs/top.png)
![Bottom](docs/bottom.png)

## Hardware

| Ref | Part | Function |
|---|---|---|
| U1 | PocketBeagle (back side) | Main processor |
| U2 | Adafruit 2.8" TFT SPI display (#1770) | Drawing screen |
| R1, R2 | 10k potentiometers | X / Y cursor control |
| SW1, SW2 | 12 mm pushbuttons | Reset drawing / change color |
| D1–D3 | Red, green, blue 0603 LEDs | Color indicator |
| R3, R4 | 1k resistors | Button pull-ups |
| R5–R7 | 330 Ω resistors | LED current limit |
| J1 | USB-A receptacle (back side) | USB host / expansion |
| C1 | 10 µF capacitor | Bulk capacitor for USB 5V |

## PocketBeagle Pin Assignments

| Signal | PocketBeagle pin | Connects to |
|---|---|---|
| POT_X | P1_19 (AIN0) | R1 wiper |
| POT_Y | P1_21 (AIN1) | R2 wiper |
| +1V8 / AGND | P1_18 / P1_17 | Pot reference / analog ground |
| BTN_RESET | P2_02 (GPIO59) | SW1 (1k pull-up to 3.3V, active low) |
| BTN_COLOR | P2_04 (GPIO58) | SW2 (1k pull-up to 3.3V, active low) |
| LED_R | P1_33 | D1 via R5 |
| LED_G | P1_35 | D2 via R6 |
| LED_B | P1_34 (GPIO26) | D3 via R7 |
| SPI_CLK | P1_08 (SPI0_SCLK) | Display CLK |
| SPI_MOSI | P1_12 (SPI0_D1) | Display MOSI |
| SPI_MISO | P1_10 (SPI0_D0) | Display MISO |
| SPI_CS | P1_06 (SPI0_CS0) | Display CS |
| LCD_DC | P1_04 (GPIO89) | Display D/C |
| LCD_RST | P1_02 (GPIO87) | Display RST |
| USB_DM / USB_DP | P1_09 / P1_11 | J1 D− / D+ |
| USB host mode | P1_05 tied to P1_07, P1_13 (ID) to GND | — |

## Board Specifications

- Size: 4.0" × 4.0", 2 layers
- Signal traces: 10 mil trace / 10 mil space
- Power traces (GND, +3V3, +5V, +1V8, AGND): 15 mil trace / 15 mil space
- Vias: 12 mil drill / 24 mil diameter
- GND copper fill on top and bottom layers
- 4 mounting holes, 3 fiducials per side
- Silkscreen: board name, revision (Rev 1A), initials

## Library Components Created

- **ADAFRUIT_2.8_TFT_SPI** (symbol + footprint, library `project_2`). The 20-pin SPI header and 4 mounting holes of the Adafruit 2.8" TFT breakout, dimensioned from Adafruit's design files (https://github.com/adafruit/2.8-TFT-Breakout-PCB).

All other parts come from the EDES301 `combo_lock` library and the standard KiCad libraries.

## Repository Layout

```
project_02/
  README.md         this file
  schematic.pdf     printable schematic
  BOM.csv           bill of materials (Designator, Qty, Description, Manufacturer, MPN)
  docs/             mechanical drawing (.pptx), top/bottom layer screenshots, MacroFab quotes
  hardware/         KiCad project (.kicad_pro, .kicad_sch, .kicad_pcb),
                    symbol library (.kicad_sym), footprint libraries (.pretty)
    MFG/            gerbers + drill files
```

## Manufacturing (MacroFab)

Through-hole parts (PocketBeagle, display, potentiometers, buttons, USB connector) are set to **DNP** and are to be hand-soldered. SMD parts are sourced by MacroFab.

| Quantity | Quote (PCB + Assembly, cheapest lead time) |
|---|---|
| 1 | $652.88 (19 business days) |
| 10 | $698.54 (19 business days) |
| 100 | $1,443.45 (39 business days) |
| 1000 | $8,213.60 (58 business days) |

## Design Notes

- **DRC exclusions:** PocketBeagle pin P2_21 (GND) is tied to ground internally on the PocketBeagle, so its missing on-board ground connection was excluded. One +5V via sits 14.74 mil from a USB_DM trace against the 15 mil power rule. That 0.26 mil gap is well within fabrication capability.
- The display's IM0–IM3 and touchscreen pins are not connected. The breakout's on-board jumpers select SPI mode.
