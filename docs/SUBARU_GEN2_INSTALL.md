# Subaru Gen2 Red Panda Install Guide

This guide adds a Red Panda to a Subaru Global Gen2 car so that openpilot can steer and control your speed at the same time, with EyeSight still active, including automatic emergency braking (AEB) on experimental branches. Controlling speed is called longitudinal control in the comma's settings. In this setup, the comma sends openpilot's steering and speed commands, and the Red Panda keeps the camera's steering commands from reaching the car.

> [!WARNING]
> **D harness cars (2023 and newer): openpilot cannot brake.** These cars protect their brake messages with SecOC. Until we make progress on that, the comma cannot send brake commands, so braking comes from the stock EyeSight camera. openpilot controls gas only.

Supported cars:
- **B harness**: 2020-22 Outback and Legacy. openpilot controls gas and brake.
- **D harness**: 2023-25 Outback, 2023 Ascent, 2024-25 Crosstrek and Impreza. openpilot controls gas only. See the warning above.

The steps, in order:

1. [Get the parts](#1-parts-required)
2. [Swap the pins on the second harness](#2-swap-the-pins-on-the-second-harness)
3. [Install both harnesses](#3-install-both-harnesses)
4. [Install the software](#4-install-the-software)
5. [Flash the Red Panda](#5-flash-the-red-panda)
6. [First drive](#6-first-drive)

After the steps there is a reference for the [Red Panda's ports](#red-panda-ports) and [LED colors](#red-panda-led-colors), then [troubleshooting](#troubleshooting).

## 1. Parts Required

A harness box is the small box at the end of a harness that the comma's cable plugs into.

- Your comma 3X or [comma 4](https://refer.comma.ai/923QRLQ) (use the link for $50 off if you don't already have one), with the Subaru B or Subaru D harness and harness box it is installed with. This guide calls it the original harness. Leave it as it came. If you moved its wires for longitudinal-only testing, put them back first.
- A **Red Panda**, for example [Konik's](https://konik.ai/shop/red-panda/).
- A **second** harness of the same type, with its own harness box, for example Konik's [Subaru B](https://konik.ai/shop/harness/?attribute_harness-type=Subaru+B) or [Subaru D](https://konik.ai/shop/harness/?attribute_harness-type=Subaru+D). This is the harness you modify in step 2, and from step 3 on this guide calls it the swapped harness. The table in step 2 is for Konik's harness, which has a 26-pin connector at the harness box.
- A **short (0.5 to 1.5 ft) USB-C to USB-C cable with every pin wired**, to connect a harness box to the Red Panda. A [comma OBD-C cable](https://comma.ai/shop/obd-c-cable) works. So does a passive USB 3.1, USB 3.2 Gen 2 or USB4 cable that lists video (DisplayPort) support. A USB 2.0 charging cable does not work, because it lacks wires the Red Panda needs. Neither the Red Panda nor the harness comes with this cable.
- A **USB-A to USB-C data cable**, to connect the Red Panda to the comma. The comma installs the Red Panda's firmware over it in step 5. The USB-A to USB-A cable that comes with Konik's Red Panda does not fit the comma.

## 2. Swap the Pins on the Second Harness

A pin swap moves wires to different positions in a connector. Nothing is cut, and you can move the wires back later. It is only performed on the second harness.

The harness has three connectors. Two of them plug into the car and the camera. Leave those alone. The third plugs into the harness box, and that is the one you work on. The swap is the same for Subaru B and Subaru D harnesses.

To read the table, hold the connector like this:

1. Point the side the wires come out of toward you.
2. Turn the connector so the row with the orange, green, pink and blue wires is on top. All eight wires you move are in that row.
3. Count along the top row from the left, 1 to 13.

Before you move anything, check that the wire at each position in the table has the color the table says. If your harness does not match, stop and ask on the sunnypilot forum or Discord.

In each row of the table, the two wires trade positions.

I found it easier to do the swaps one pair at a time, so there's only two to keep track of and it's easier to know which goes where. And make sure that they are fully seated in their new positions by giving them a good tug. It should click when they lock in.

| Swap | First wire | Its position | Second wire | Its position |
|---|---|---|---|---|
| 1 | green | 2 | blue | 4 |
| 2 | orange | 3 | pink | 5 |
| 3 | pink | 10 | orange | 12 |
| 4 | green | 11 | blue | 9 |

[This forum post](https://community.sunnypilot.ai/t/how-to-flip-can-bus-pairs-on-hyundai-kia-genesis-camera-harness/2276?u=mpurnell1) has a video that shows the best way to move the pins. It shows a Hyundai harness, and the method is the same.

## 3. Install Both Harnesses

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

Then plug the USB-A to USB-C data cable into the Red Panda's **USB-A port** and leave it there.

- If the comma's **aux USB-C port** is free, plug the other end into it now and leave it plugged in. The aux USB-C port is the comma's other USB-C port, the one the OBD-C cable is not in. The comma will then update the Red Panda's firmware whenever an update is needed.
- If the aux USB-C port is in use, for example by a chestnut, leave that end where you can reach it. You plug it in only to flash, in step 5.

## 4. Install the Software

Install one of these branches on the comma, the same way you installed the software it runs now. The comma restarts when the install finishes.

sunnypilot:
- `mpurnell1/subaru-gen2-long` is the standard one. EyeSight's automatic emergency braking is off while openpilot longitudinal is on.
- `mpurnell1/subaru-gen2-long-aeb` is experimental. EyeSight's automatic emergency braking stays on.

Stock openpilot:
- `mpurnell1/subaru-gen2-long-op` is the standard one, as above.
- `mpurnell1/subaru-gen2-long-aeb-op` is the experimental one, as above.

## 5. Flash the Red Panda

Flashing involves using the comma device to install new firmware onto your Red Panda.

The comma flashes the Red Panda when it starts up, so it may already have happened when the comma restarted in step 4.

1. Look at the comma's alerts. **Subaru Red Panda firmware updated** means the flash worked, and you can go on to step 6. The alert stays until you start the car or reboot the comma.
2. If the alert is not there, turn the car **off**, make sure the USB-A to USB-C data cable is in the comma's aux USB-C port, and reboot the comma from its device settings or by unplugging its OBD-C cable and plugging it back in. Look again once the comma has started up.
3. If the alert is still not there, your car may not be saved on the comma yet. Start the car, wait one minute, and turn it off. Then reboot the comma once more and look again.
4. If there is still no alert, go on to step 6. The Red Panda may have been flashed at an earlier start, and on the first drive openpilot steers only if it was.

Leave the data cable plugged in while the comma is starting up. A flash that is interrupted can leave the Red Panda unable to start, and [troubleshooting](#troubleshooting) has the repair. If the flash fails, the comma shows **Subaru Red Panda firmware update failed** with the reason.

If the data cable stays in the aux USB-C port, you are done. Later updates are flashed whenever the comma starts up.

If the aux USB-C port is needed for something else, unplug the data cable from the comma and plug back in what was there. When a later software update brings new Red Panda firmware, the comma shows a reminder after your next drive, and you repeat these steps.

## 6. First Drive

1. Start the car. Do not change any settings yet.
   - You should see no EyeSight or dashboard warnings.
   - If you can see the Red Panda's LED, its green light comes on a few seconds after the car starts.
2. Take a short drive and engage openpilot the way you normally do.
   - openpilot should steer, and the car's own adaptive cruise should control your speed. That confirms the Red Panda is flashed, wired in the right order and connected to the comma.
3. Park, with the car still on. Open **Settings -> Developer** and find **sunnypilot Longitudinal Control (Alpha)**. On stock openpilot it is **openpilot Longitudinal Control (Alpha)**, and on a comma 4 it is **alpha longitudinal**.
   - The toggle being there confirms the pin swap is correct.
4. Turn that toggle on and confirm. openpilot will restart, which takes a few seconds. You do not need to turn the car off.
5. Drive again and engage openpilot.
   - openpilot should now steer and control your speed, with no EyeSight warnings.

If anything feels wrong while you are driving, take over the way you always would, with the brake pedal or the steering wheel, or disengage completely by turning off cruise.

## Red Panda Ports

The two ports on the Red Panda do different jobs and are **not interchangeable**.

| Red Panda port | Purpose | Connects to | Cable |
|---|---|---|---|
| **USB-C** | The car's signals and 12 V power | The original harness's box | Short USB-C to USB-C cable |
| **USB-A** | Flashing firmware | The comma's aux USB-C port | USB-A to USB-C data cable |

## Red Panda LED Colors

With the car off:
- **Slow blue blink**: normal. The Red Panda is in low power.

With the car on:
- **Red fading in and out, with blue flickering**: normal.
- **Green on**: openpilot can steer. The Red Panda is connected to the comma and keeps the camera's steering commands from reaching the car.
- **Green off**: the Red Panda is not connected to the comma, and the car's own lane keeping steers. If the connection is lost while driving, steering goes back to the car's own lane keeping within half a second.

While the comma is flashing it:
- **Solid green with a red flicker**: firmware is being written. Unplugging the data cable now can leave the Red Panda unable to start.

## Troubleshooting

- **No firmware alert shows in step 5**
  - Confirm the USB-A to USB-C data cable is in the Red Panda's **USB-A port**, not its USB-C port, and in the comma's aux USB-C port.
  - Confirm it is a data cable. Some USB cables only charge.
  - Confirm the comma is on one of the branches in step 4.
- **The comma shows Subaru Red Panda firmware update failed**
  - Unplug the USB-A to USB-C data cable, plug it back in, and reboot the comma. If it fails again, share the reason shown in the alert.
- **The Red Panda's LED stays dark after a flash was interrupted**
  - The first flash also replaces the Red Panda's bootloader. If the cable is pulled during that, the Red Panda may not start again.
  - With the car off, hold the DFU button on the Red Panda while you plug its USB-A port into the comma's aux USB-C port, then reboot the comma. The comma repairs the bootloader and then flashes the firmware.
- **The Red Panda's green light never comes on, or the car's own lane keeping steers instead of openpilot**
  - Confirm the cable between the original harness's box and the Red Panda's **USB-C port** is one the [parts list](#1-parts-required) allows.
  - Confirm the order in [step 3](#3-install-both-harnesses). In the other order the comma and the Red Panda are not connected.
- **EyeSight warning**
  - Turn the car off. Unplug the Red Panda's USB-C cable and the comma's OBD-C cable from the harness boxes. With nothing plugged into the boxes the car is stock again, and the warning should clear the next time you start it.
  - Check all four swaps on the swapped harness against the table in step 2, and check that the original harness was not modified.
- **The longitudinal control toggle in step 6 is not in Settings -> Developer**
  - The comma does not see the swapped harness. Check all four swaps against the table in step 2, and check the order in [step 3](#3-install-both-harnesses).
- **Going back to stock**
  - Unplug the Red Panda's USB-C cable from the original harness's box, and plug the comma's OBD-C cable into that box. openpilot then steers and the car's own adaptive cruise controls your speed, as before this install. Both harnesses can stay in place.
  - To drive without the comma, unplug its OBD-C cable too. With nothing plugged into the boxes the car is stock.
