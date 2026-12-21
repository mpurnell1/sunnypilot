# Subaru Gen2 Dual-Panda Install and Flashing Guide

This guide covers installing and flashing the inline Red Panda bridge for Subaru Global Gen2 cars so openpilot can run steering and longitudinal control at the same time while keeping EyeSight active.

Supported platforms:
- **B harness** (full longitudinal: gas + hydraulic brake): 2020-22 Outback and Legacy
- **D harness** (gas longitudinal, EyeSight keeps hydraulic braking): 2023-25 Outback, 2023 Ascent, 2024-25 Crosstrek and Impreza

## 1. Parts Required

- Your comma 3X or comma 4 and its **stock** Subaru B or Subaru D harness + harness box (if you previously pin-swapped your original harness for longitudinal-only testing, restore it to stock pinout first).
- An external **Red Panda** (STM32H7, e.g. from Konik).
- A **second** Subaru B or Subaru D harness + harness box (for example, Konik's Subaru B or Subaru D harness, which uses the 26-pin v1 harness-box connector), pin-swapped using the table below so the powertrain CAN bus crosses the relay instead of the steering bus.
- A **short (0.5 to 1.5 ft) full-pin USB-C to USB-C cable**: either a comma OBD-C cable or a passive USB 3.1 / 3.2 Gen 2 (or USB4) cable that explicitly lists **video / DisplayPort Alt Mode (4K/8K)** support (NOT a USB 2.0 charging cable or an active cable, which omits the SuperSpeed/SBU1 pins needed for CAN and relay control), to connect the swapped v1 harness box's USB-C port to the Red Panda's **USB-C port**.
- A **USB-A to USB-C data cable** to connect the Red Panda's **USB-A port** to the comma's open USB-C port during flashing.

## 2. Red Panda Ports (USB-C vs USB-A)

The two ports on the Red Panda serve completely different purposes and are **not interchangeable**:

| Red Panda Port | Purpose | Connects To | Cable Required |
|---|---|---|---|
| **USB-C** (OBD-C) | Car CAN buses, relay control (SBU1), 12V power, ignition | **Swapped v1 harness box** USB-C port | Short passive USB 3.1/3.2 Gen 2 (or USB4) with video/DP Alt Mode, or comma OBD-C |
| **USB-A** (Host USB 2.0) | Firmware flashing and diagnostics only (unplugged while driving) | **comma's open USB-C port** (offroad only) | USB-A to USB-C data cable |

Do **not** plug the Red Panda's USB-C port into the comma's USB-C port. The Red Panda's USB-C port carries raw vehicle CAN/12V over comma's OBD-C pinout, not standard USB host data.

## 3. Harness Preparation

### Original comma harness (car side)
- Must be in **stock pinout** (reverse any prior pin swap).

### Second v1 harness (camera side, 26-pin Molex 501646-2600, e.g. Konik Subaru B/D)
This pin swap is done on the **center connector of the Y** that plugs into the harness box (the same connector position as the 18-pin swap on a comma v3 harness). Do not modify either of the vehicle or camera end plugs. Same swap for both Subaru B and Subaru D. Verify your starting wire positions and colors before depinning in case a third-party harness differs from comma's published spec:

| Swap | Wire | From | Trades with | From |
|---|---|---|---|---|
| 1 | green | top 2 (pin 24) | blue | top 4 (pin 20) |
| 2 | orange | top 3 (pin 22) | pink | top 5 (pin 18) |
| 3 | pink | top 10 (pin 8) | orange | top 12 (pin 4) |
| 4 | green | top 11 (pin 6) | blue | top 9 (pin 10) |

**Orientation:** wire side toward you, the row holding the orange, green, pink, and blue wires on top, with that row's black wire at the left. Positions count 1 to 13 from the left, and all eight wires are in that top row.

## 4. Inline Wiring Order

Chain the two harnesses in series between the EyeSight camera and the vehicle harness. **The order matters:**

```text
  [EyeSight Camera]
         |
   [Swapped v1 Harness (26-pin)] ---> [v1 Harness Box] <--- full-pin USB-C to USB-C (OBD-C) ---> [Red Panda USB-C port]
         |                                                                                             (USB-A port: unplugged
         |                                                                                              while driving; connects
         |                                                                                              to comma 2nd USB-C port
         |                                                                                              offroad for flashing)
   [Stock comma Harness] -----------> [Stock Harness Box] <--- comma OBD-C cable --------------> [comma 3X / comma 4 main port]
         |
  [Vehicle Wiring Harness]
```

Why this order is required:
- The swapped v1 harness box and Red Panda sit closest to the EyeSight camera and break the powertrain bus across the v1 box's relay.
- The comma's stock harness sits on the car side of the Red Panda so the comma intercepts steering on Bus 0 while tapping the car-side powertrain bus on Bus 1, where both pandas communicate over CAN (`0x223`-`0x227`, `0x229`, `0x22E`, `0x22F`).
- No USB cable between the comma and the Red Panda is needed while driving.

> [!NOTE]
> **Optional tip for future updates:** If you are tucking the Red Panda inside the overhead console (sunglasses holder / dome light assembly), you can leave a USB-A to USB-C cable plugged into the Red Panda's **USB-A port** with the free USB-C end accessible, and only plug it into the comma's second USB-C port when offroad to flash an update. Reflashing should be rare once everything is dialed in, though it may be required occasionally during early development.

## 5. Software Branch

Install one of the Gen2 branches on your comma before flashing:
- `mpurnell1/subaru-gen2-long` (standard, disables stock AEB under openpilot longitudinal)
- `mpurnell1/subaru-gen2-long-aeb` (experimental, keeps stock AEB pass-through)

Make sure the comma has booted once in the car (or select your Subaru model under Settings -> Vehicle) so it knows it is on a Subaru.

## 6. Flashing the Red Panda (Offroad)

1. Turn the car **off** (the comma must be **offroad** with ignition off).
2. Unplug the OBD-C (USB-C) cable from the Red Panda so it is disconnected from the v1 harness box.
3. Connect the Red Panda's **USB-A port** to the comma's **open (second) USB-C port** using a USB-A to USB-C data cable.
4. Within a few seconds, an alert appears in the comma's offroad notifications:
   - **New / stock Red Panda**: prompts to flash the Subaru bridge firmware.
   - **Outdated bridge firmware**: prompts to update the Subaru bridge firmware.
   - If the Red Panda is already running the latest bridge firmware, no prompt appears.
5. Tap the prompt to flash and wait about 10 to 20 seconds without unplugging USB (see [LED Status](#7-verifying-operation-and-led-status) below for all states):
   - **Flashing in progress**: comma alert says flashing is in progress; Red Panda LED shows solid green with red flickering while writing (it may go dark briefly during first-time bootstub recovery).
   - **Flashing complete**: comma alert clears automatically; Red Panda reboots and switches to a **slow blue blink**.
   - **Flashing failed**: comma displays a failure alert with the error reason and a **Retry Flash** option; Red Panda stays in bootstub (solid green/red) or its previous firmware instead of blinking slow blue.
6. Unplug the USB-A to USB-C cable from the comma's second port, reconnect the full-pin USB-C to USB-C (OBD-C) cable between the v1 harness box and the Red Panda's **USB-C port**, and start the car.

## 7. Verifying Operation and LED Status

When powered, the Red Panda LED shows its state:
- **Solid green + red flicker**: flashing in progress (bootstub/flasher active).
- **Slow blue blink**: booted in passive bridge mode (v1 box relay physically closed, stock pass-through; waiting for openpilot heartbeat `0x22E`).
- **Solid green**: active bridge mode (relay open, openpilot longitudinal armed and heartbeats healthy).
- **Red**: fault or safety latch (heartbeat timeout, watchdog reset, or local AEB pass-through latched). Any heartbeat or echo loss fails the relay closed to stock wiring within 250 ms.

### First Drive Checklist
1. Key on with openpilot longitudinal disabled first: confirm no EyeSight or dashboard warnings, and steering + stock ACC work normally.
2. Open **Settings -> Developer** and confirm **openpilot Longitudinal Control (Alpha)** (or **alpha longitudinal** on comma 4) appears and can be enabled. That toggle showing up is your confirmation that the Red Panda flashed properly, is wired in the right order, and is talking to the comma over CAN.
3. Enable **openpilot Longitudinal Control (Alpha)** (or **alpha longitudinal**), key-cycle the car, and verify both steering and longitudinal engage cleanly with no EyeSight warnings.
4. *(Optional, if the Red Panda is mounted where you can see the LED)* Confirm the LED switches from slow blue blink to solid green once active and drops back cleanly when disengaged or keyed off.

## 8. Troubleshooting

- **No flash prompt when plugged into the comma**:
  - Confirm you are using the Red Panda's **USB-A port** (not its USB-C port) into the comma's second USB-C port, with a **data-capable** USB-A to USB-C cable.
  - Confirm the comma is **offroad** (ignition off) and on `mpurnell1/subaru-gen2-long` (or `subaru-gen2-long-aeb`) with a Subaru fingerprint or manual vehicle selection.
- **Flash failed alert on comma**:
  - Note the error message shown in the comma alert, unplug and replug the USB-A to USB-C cable, and tap **Retry Flash**.
  - If it still fails, share the error text (or logs from the device) so we can diagnose it.
- **Red Panda LED stays dark or car falls back to stock ACC**:
  - Confirm the cable between the v1 harness box and the Red Panda's **USB-C port** is a **full-pin USB-C 3.1/3.2 Gen 2 (or comma OBD-C) cable**, not a USB 2.0 cable.
  - Confirm the series order: **Camera -> Swapped v1 Harness/Box (Red Panda) -> Stock comma Harness/Box (comma) -> Car**. Reversing the two harnesses breaks Bus-1 communication.
- **EyeSight fault on key-on**:
  - Confirm the original comma harness is back to stock pinout and double-check all four swaps on the v1 26-pin connector.
  - Unplugging the Red Panda from the v1 harness box immediately returns the powertrain bus to a straight physical pass-through (stock behavior).
