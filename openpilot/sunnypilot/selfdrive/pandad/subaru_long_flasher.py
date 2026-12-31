#!/usr/bin/env python3
"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import os
import re
import subprocess
import sys
import threading

from openpilot.cereal import messaging
from opendbc.car.structs import car
from panda import Panda, PandaDFU
from openpilot.common.hardware.usb import get_usb_state
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog
from openpilot.selfdrive.selfdrived.alertmanager import set_offroad_alert

FW_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "subaru_long_fw.bin.signed")
FW_BUILD_RE = re.compile(rb"SUBARU-STEERING-v\d+-([0-9A-F]{4})\x00")
FLASH_TIMEOUT = 180  # s
DFU_USB_ID = (0x0483, 0xdf11)


def get_fw_build() -> int:
  """The build number a Red Panda running this image reports in Steering_Panda_Status."""
  with open(FW_PATH, "rb") as f:
    match = FW_BUILD_RE.search(f.read())
  assert match is not None, "no build number in the image"
  return int(match.group(1), 16)


def _is_subaru() -> bool:
  params = Params()

  # check fixed fingerprint
  if bundle := params.get("CarPlatformBundle"):
    if bundle.get("brand") == "subaru":
      return True

  # check cached fingerprint
  CP_bytes = params.get("CarParamsPersistent")
  if CP_bytes is not None:
    CP = messaging.log_from_bytes(CP_bytes, car.CarParams)
    if CP.brand == "subaru":
      return True

  return False

def _flash_panda(panda: Panda) -> bool:
  serial = panda.get_usb_serial()
  if not panda.bootstub and panda.up_to_date(fn=FW_PATH):
    cloudlog.info(f"Subaru Red Panda {serial} already up to date")
    return False

  cloudlog.info(f"Flashing Subaru Red Panda {serial}")
  panda.flash(fn=FW_PATH)
  if panda.bootstub:
    # a factory Red Panda's release bootloader refuses this image's debug signature
    assert panda.recover(), "bootloader not replaced"
    panda.flash(fn=FW_PATH)
  assert not panda.bootstub and panda.up_to_date(fn=FW_PATH), "image not running after flash"
  cloudlog.info(f"Successfully flashed Subaru Red Panda {serial}")
  return True


def _red_pandas(usb_state: list[dict]) -> list[dict]:
  # the comma three's internal panda is on USB too; a panda puts its type in bcdDevice, which reads without opening it
  return [d for d in usb_state if d["vendorId"] in Panda.USB_VIDS and d["productId"] in Panda.USB_PIDS and
          d["bcdDevice"] >> 8 == Panda.HW_TYPE_RED_PANDA[0]]


def _in_dfu(usb_state: list[dict]) -> list[dict]:
  return [d for d in usb_state if (d["vendorId"], d["productId"]) == DFU_USB_ID]


def _flash_all() -> None:
  for serial in PandaDFU.usb_list():
    cloudlog.info(f"Subaru Red Panda in DFU mode found, flashing recovery {serial}")
    PandaDFU(serial).recover()  # it comes back as a new device, which gets its own look
  for device in _red_pandas(get_usb_state()):
    with Panda(device["serial"]) as panda:
      if _flash_panda(panda):
        set_offroad_alert("Offroad_SubaruRedPandaUpdated", True)
  set_offroad_alert("Offroad_SubaruRedPandaUpdate", False)


class RedPandaFlasher:
  """Flashes a gen2 Subaru's Red Panda whenever one shows up on USB with the car off."""
  MAX_FAILURES = 3

  def __init__(self):
    self.thread: threading.Thread | None = None
    self.checked: set[tuple[int, int]] = set()
    self.failures = 0

  @property
  def flashing(self) -> bool:
    return self.thread is not None and self.thread.is_alive()

  def flash(self) -> None:
    try:
      # the panda library waits without limit for a panda to come back from a reset
      ret = subprocess.run([sys.executable, __file__], timeout=FLASH_TIMEOUT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
      failed, output = ret.returncode != 0, ret.stdout.strip()
    except subprocess.TimeoutExpired:
      failed, output = True, "timed out"
    cloudlog.event("Subaru Red Panda flash done", output=output[-1000:], error=failed)
    self.failures = self.failures + 1 if failed else 0
    set_offroad_alert("Offroad_SubaruRedPandaUpdateFailed", failed, output.splitlines()[-1] if output else None)

  def update(self, car_off: bool, usb_state: list[dict]) -> None:
    # a panda gets a new device number each time it comes up, so each one is looked at once
    present = {(d["busnum"], d["devnum"]) for d in _red_pandas(usb_state) + _in_dfu(usb_state)}
    if not car_off or self.flashing or present <= self.checked or self.failures >= self.MAX_FAILURES or not _is_subaru():
      return
    self.checked = present
    self.thread = threading.Thread(target=self.flash, daemon=True)
    self.thread.start()


if __name__ == '__main__':
  # the panda library tries SPI whenever a panda leaves USB, and that bus is pandad's
  Panda.spi_connect = classmethod(lambda cls, serial: (None, None, None, False))  # ty: ignore[invalid-assignment]
  PandaDFU.spi_connect = staticmethod(lambda dfu_serial: (None, None))  # ty: ignore[invalid-assignment]
  _flash_all()
