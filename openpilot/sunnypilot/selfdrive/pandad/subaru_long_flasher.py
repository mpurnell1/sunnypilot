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
import time

from openpilot.cereal import messaging
from opendbc.car.structs import car
from panda import Panda, PandaDFU
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog
from openpilot.selfdrive.selfdrived.alertmanager import set_offroad_alert

FW_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "subaru_long_fw.bin.signed")
FW_BUILD_RE = re.compile(rb"SUBARU-STEERING-v\d+-([0-9A-F]{4})\x00")
FLASH_TIMEOUT = 180  # s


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


def _flash_all() -> None:
  # the internal panda is on SPI, so a panda on USB is an external one, and one in DFU mode is held there by its button
  try:
    for serial in PandaDFU.usb_list():
      cloudlog.info(f"Subaru Red Panda in DFU mode found, flashing recovery {serial}")
      PandaDFU(serial).recover()
      time.sleep(1)
    for serial in Panda.usb_list():
      with Panda(serial) as panda:
        if panda.get_type() == Panda.HW_TYPE_RED_PANDA and _flash_panda(panda):
          set_offroad_alert("Offroad_SubaruRedPandaUpdated", True)
  except Exception as e:
    cloudlog.exception("Failed to flash Subaru Red Panda")
    set_offroad_alert("Offroad_SubaruRedPandaUpdateFailed", True, str(e))


def flash_subaru_long() -> None:
  if not _is_subaru() or not (Panda.usb_list() or PandaDFU.usb_list()):
    return

  try:
    # the panda library waits without limit for a panda to come back from a reset
    subprocess.run([sys.executable, __file__], timeout=FLASH_TIMEOUT, check=False)
  except subprocess.TimeoutExpired:
    cloudlog.error("Subaru Red Panda flash timed out")
    set_offroad_alert("Offroad_SubaruRedPandaUpdateFailed", True, "timed out")


if __name__ == '__main__':
  _flash_all()
