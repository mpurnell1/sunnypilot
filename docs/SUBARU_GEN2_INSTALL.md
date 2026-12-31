# Subaru Gen2 Red Panda Install Guide

This guide details the steps for adding a Red Panda to a Subaru Global Gen2 car so that openpilot can steer and control your speed at the same time, with EyeSight still active, including automatic emergency braking (AEB) on experimental branches. Controlling speed is called longitudinal control in the comma's settings. In this setup, the comma sends openpilot's steering and speed commands, and the Red Panda keeps the camera's steering commands from reaching the car.

> [!WARNING]
> **D harness cars (2023 and newer): openpilot cannot brake.** These cars protect their brake messages with SecOC. Until we make progress on that, the comma cannot send brake commands, so braking comes from the stock EyeSight camera. openpilot controls gas only.

Supported cars:
- **B harness**: 2020-22 Outback and Legacy. openpilot controls gas and brake.
- **D harness**: 2023-25 Outback, 2023 Ascent, 2024-25 Crosstrek and Impreza. openpilot controls gas only. See the warning above.

The steps, in order:

1. [Get the parts](#1-parts-required)
2. [Flash the Red Panda](#2-flash-the-red-panda)
3. [Swap the pins on the second harness](#3-swap-the-pins-on-the-second-harness)
4. [Install both harnesses](#4-install-both-harnesses)
5. [Install the software](#5-install-the-software)
6. [First drive](#6-first-drive)

After the steps there are instructions for [updating the Red Panda](#updating-the-red-panda), a reference for the [Red Panda's ports](#red-panda-ports) and [LED colors](#red-panda-led-colors), then [troubleshooting](#troubleshooting).

## 1. Parts Required

A harness box is the small box at the end of a harness that the comma's cable plugs into.

- Your comma 3X or [comma 4](https://refer.comma.ai/923QRLQ) (use the link for $50 off if you don't already have one), with the Subaru B or Subaru D harness and harness box it is installed with. This guide calls it the original harness. Leave it as it came. If you moved its wires for longitudinal-only testing, put them back first.
- A **Red Panda**, for example [Konik's](https://konik.ai/shop/red-panda/).
- A **second** harness of the same type, with its own harness box, for example Konik's [Subaru B](https://konik.ai/shop/harness/?attribute_harness-type=Subaru+B) or [Subaru D](https://konik.ai/shop/harness/?attribute_harness-type=Subaru+D). This is the harness you modify in step 3, and from step 4 on this guide calls it the swapped harness. The table in step 3 is for Konik's harness, which has a 26-pin connector at the harness box.
- A **short (0.5 to 1.5 ft) USB-C to USB-C cable with every pin wired**, to connect a harness box to the Red Panda. A [comma OBD-C cable](https://comma.ai/shop/obd-c-cable) works. So does a passive USB 3.1, USB 3.2 Gen 2 or USB4 cable that lists video (DisplayPort) support. A USB 2.0 charging cable does not work, because it lacks wires the Red Panda needs. Neither the Red Panda nor the harness comes with this cable.
- A **USB-A to USB-A cable**, to flash the Red Panda from a computer. Konik's Red Panda comes with one.
- A **Windows, Mac or Linux computer** with a USB-A port.
- Recommended: a **USB-C to USB-A OTG adapter**, for example [this one](https://www.amazon.com/dp/B07BS8SRWH). It connects the Red Panda to the comma, together with the USB-A to USB-A cable. New Red Panda firmware is then installed by the comma while the car is off, and you do not need a computer or access to the Red Panda again. A USB-C to USB-A charging cable does not work, because the comma treats it as a charger.

## 2. Flash the Red Panda

Flashing installs new firmware onto your Red Panda. This needs to be done on a computer, before the Red Panda goes in the car. If a later update brings new Red Panda firmware, see [updating the Red Panda](#updating-the-red-panda).

1. Make sure nothing is plugged into the Red Panda. Then connect its **USB-A port** to your computer with the USB-A to USB-A cable.
2. Install [uv](https://docs.astral.sh/uv/), which runs the flashing script. Open a terminal (PowerShell on Windows) and run the line for your computer:
   - Windows: `winget install astral-sh.uv`
   - Mac or Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
3. Close the terminal and open a new one. Run the [flashing script](https://github.com/mpurnell1/sunnypilot/blob/subaru-gen2-long/tools/subaru_red_panda/flash.py):

   ```
   uv run https://raw.githubusercontent.com/mpurnell1/sunnypilot/subaru-gen2-long/tools/subaru_red_panda/flash.py
   ```

   On Linux, if it says to use sudo, put `sudo "$(which uv)"` in place of `uv`.
4. Wait for **Done. The Red Panda is flashed.** Then unplug it.

**If the script says Windows needs a driver**, leave the Red Panda plugged in so you can continue from the same point, and then:

1. Open [Zadig](https://zadig.akeo.ie). Download it first if you do not have it.
2. Choose **Options -> List All Devices**, then pick **DFU in FS Mode** or **STM32 BOOTLOADER** from the list. Do not pick anything else, because changing the driver on another device can stop it from working.
   - If neither is in the list, put the Red Panda in DFU mode yourself: unplug it, hold its DFU button while you plug it back into the computer, then let go. Its light stays off in DFU mode.
3. Choose **WinUSB** and click **Install Driver**.
4. Run the flashing script again.

If it stops for any other reason, leave the Red Panda plugged in and run it again. If that does not finish it, see [troubleshooting](#troubleshooting).

## 3. Swap the Pins on the Second Harness

A pin swap moves wires to different positions in a connector. Nothing is cut, and you can move the wires back later. It is only performed on the second harness.

The harness has three connectors. Two of them plug into the car and the camera. Leave those alone. The third plugs into the harness box, and that is the one you work on. The swap is the same for Subaru B and Subaru D harnesses.

To read the table, hold the connector like this:

1. Point the side the wires come out of toward you.
2. Turn the connector so the row with the orange, green and blue wires is on top. All eight wires you move are in that row.
3. Count along the top row from the left, 1 to 13.

Before you move anything, check that the wire at each position in the table has the color the table says. If your harness does not match, stop and ask on the sunnypilot forum or Discord.

In each row of the table, the two wires trade positions.

I found it easier to do the swaps one pair at a time, so there's only two to keep track of and it's easier to know which goes where. And make sure that they are fully seated in their new positions by giving them a good tug. It should click when they lock in.

| Swap | First wire | Its position | Second wire | Its position |
|---|---|---|---|---|
| 1 | green | 2 | blue | 4 |
| 2 | orange | 3 | black | 5 |
| 3 | black | 10 | orange | 12 |
| 4 | green | 11 | blue | 9 |

[This forum post](https://community.sunnypilot.ai/t/how-to-flip-can-bus-pairs-on-hyundai-kia-genesis-camera-harness/2276?u=mpurnell1) has a video that shows the best way to move the pins. It shows a Hyundai harness, and the method is the same.

## 4. Install Both Harnesses

Do this with the car off. The comma's harness is already installed between the EyeSight camera and the car's plug. Both harnesses now go there, one after the other, in this order:

```text
EyeSight camera
      |
original harness --- its harness box --- short USB-C cable ----- Red Panda (USB-C port)
      |
swapped harness ---- its harness box --- comma's OBD-C cable --- comma (main OBD-C port)
      |
car's plug
```

1. Unplug the comma's OBD-C cable from the original harness box.
2. Unplug the original harness from the car's plug. Leave it plugged into the camera.
3. Plug the swapped harness between the original harness and the car's plug.
4. Plug the comma's OBD-C cable into the swapped harness's box.
5. Plug the short USB-C cable into the original harness's box and into the Red Panda's **USB-C port**.

The original harness, with the Red Panda, goes nearest the camera. The swapped harness, with the comma, goes nearest the car. In the other order the comma and the Red Panda are not connected, and openpilot cannot steer.

Do **not** plug the Red Panda's USB-C port into the comma. That port carries the car's signals and 12 V, not normal USB.

If you have the OTG adapter:

1. Plug the USB-A to USB-A cable into the Red Panda's **USB-A port** and into the adapter.
2. Plug the adapter into the comma's **aux USB-C port**. The aux USB-C port is the comma's other USB-C port, the one the OBD-C cable is not in.

You can leave the adapter plugged into the comma. If you use the aux USB-C port for something else, for example a chestnut, leave the cable and adapter on the Red Panda with the adapter within reach of the comma, and plug it in only for firmware updates. Either way, the Red Panda itself can be tucked away.

If you do not have the adapter, leave the Red Panda's **USB-A port** empty and put the Red Panda where you can reach it. You will need to unplug it for firmware updates.

## 5. Install the Software

Install one of these branches on the comma, the same way you installed the software it runs now. The comma restarts when the install finishes.

sunnypilot:
- `mpurnell1/subaru-gen2-long` is the standard one. EyeSight's automatic emergency braking is off while openpilot longitudinal is on.
- `mpurnell1/subaru-gen2-long-aeb` is experimental. EyeSight's automatic emergency braking stays on.

Stock openpilot:
- `mpurnell1/subaru-gen2-long-op` is the standard one, as above.
- `mpurnell1/subaru-gen2-long-aeb-op` is the experimental one, as above.

## 6. First Drive

1. Start the car. Leave the settings alone for now, because the first drive checks steering on its own.
   - You should see no EyeSight or dashboard warnings.
   - If you can see the Red Panda's LED, it pulses between green and amber within a few seconds of the car starting.
2. Take a short drive and engage openpilot the way you normally do.
   - openpilot should steer, and the car's own adaptive cruise should control your speed. That confirms the Red Panda is flashed, wired in the right order and connected to the comma.
3. Park, with the car still on. Open **Settings -> Developer** and find **sunnypilot Longitudinal Control (Alpha)**. On stock openpilot it is **openpilot Longitudinal Control (Alpha)**, and on a comma 4 it is **alpha longitudinal**.
   - The toggle being there confirms the pin swap is correct.
4. Turn that toggle on and confirm. openpilot will restart, which takes a few seconds. You do not need to turn the car off.
5. Drive again and engage openpilot.
   - openpilot should now steer and control your speed, with no EyeSight warnings.

If anything feels wrong while you are driving, take over the way you always would, with the brake pedal or the steering wheel, or disengage completely by turning off cruise.

## Updating the Red Panda

Some software updates come with new Red Panda firmware.

With the OTG adapter:

1. After the software update is installed, turn the car off and make sure the adapter is plugged into the comma's aux USB-C port. The firmware is then installed automatically, usually within a minute.
2. Wait for the comma to show **Subaru Red Panda firmware updated**. Do not unplug the Red Panda or the adapter before then, because an interrupted install can leave the Red Panda not working until it is flashed again. If no message shows, the Red Panda already has the latest firmware.

If the comma shows **Subaru Red Panda firmware update failed**, check that both ends of the USB-A cable and the adapter are plugged in, then restart the comma.

Without the adapter, the comma shows **Subaru Red Panda firmware update available** when the Red Panda needs new firmware. Unplug the Red Panda from the car and repeat [step 2](#2-flash-the-red-panda).

## Red Panda Ports

The two ports on the Red Panda do different jobs and are **not interchangeable**.

| Red Panda port | Purpose | Connects to | Cable |
|---|---|---|---|
| **USB-C** | The car's signals and 12 V power | The original harness's box | Short USB-C to USB-C cable |
| **USB-A** | Flashing firmware | A computer for the first flash, then the comma's aux USB-C port through the OTG adapter for updates | USB-A to USB-A cable |

## Red Panda LED Colors

With the car off:
- **Slow blue blink**: normal. The Red Panda is in low power.

With the car on:
- **Pulsing between green and amber**: openpilot can steer. The Red Panda is connected to the comma and keeps the camera's steering commands from reaching the car. This is the green light with the red one fading in and out over it. Blue may flicker too.
- **Red fading in and out, with no green**: the Red Panda is flashed but not connected to the comma, and the car's own lane keeping steers. If the connection is lost while driving, steering goes back to the car's own lane keeping within half a second.
- **Solid blue**: the Red Panda is most likely not flashed. Go back to [step 2](#2-flash-the-red-panda).

While you are flashing it:
- **Fast green blink**: the Red Panda is ready to be flashed.
- **Solid green with a red flicker**: firmware is being written. Unplugging it now can leave the Red Panda unable to start.
- **No light**: normal partway through the first flash. On Windows, this is when the script may say it needs a driver.

## Troubleshooting

- **The flashing script does not find the Red Panda**
  - Confirm the cable is in the Red Panda's **USB-A port**, not its USB-C port.
  - Try another USB port on the computer.
- **The flashing script stops, or the Red Panda's light stays dark afterward**
  - The first flash also replaces the Red Panda's bootloader. If that is interrupted, the Red Panda may not start again until you repair it.
  - Unplug the Red Panda. Hold its DFU button while you plug it back into the computer, then let go and run the flashing script again. If it says Windows needs a driver, follow the driver steps in [step 2](#2-flash-the-red-panda).
  - If it still does not finish, share everything the script printed.
- **The comma does not start, or loses its connection**
  - Unplug the OTG adapter from the comma and restart it. If it starts without the adapter, plug the adapter in only for firmware updates, after the comma has started.
- **The Red Panda's green light never comes on, or the car's own lane keeping steers instead of openpilot**
  - Confirm the Red Panda is flashed. If its light is solid blue with the car on, repeat [step 2](#2-flash-the-red-panda).
  - Confirm the cable between the original harness's box and the Red Panda's **USB-C port** is one the [parts list](#1-parts-required) allows.
  - Confirm the order in [step 4](#4-install-both-harnesses). In the other order the comma and the Red Panda are not connected.
- **EyeSight warning**
  - Turn the car off. Unplug the Red Panda's USB-C cable and the comma's OBD-C cable from the harness boxes. With nothing plugged into the boxes the car is stock again, and the warning should clear the next time you start it.
  - Check all four swaps on the swapped harness against the table in step 3, and check that the original harness was not modified.
- **The longitudinal control toggle in step 6 is not in Settings -> Developer**
  - The comma does not see the swapped harness. Check all four swaps against the table in step 3, and check the order in [step 4](#4-install-both-harnesses).
- **Going back to stock**
  - Unplug the Red Panda's USB-C cable from the original harness's box, and plug the comma's OBD-C cable into that box. openpilot then steers and the car's own adaptive cruise controls your speed, as before this install. Both harnesses can stay in place.
  - To drive without the comma, unplug its OBD-C cable too. With nothing plugged into the boxes the car is stock.
