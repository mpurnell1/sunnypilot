#!/usr/bin/env python3
"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
import os
import re

from openpilot.cereal import messaging
from opendbc.car.structs import car
from panda import Panda
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog
from openpilot.selfdrive.selfdrived.alertmanager import set_offroad_alert

FW_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "subaru_long_fw.bin.signed")
FW_BUILD_RE = re.compile(rb"SUBARU-STEERING-v\d+-([0-9A-F]{4})\x00")


def get_fw_build() -> int:
  """The build number a Red Panda running this image reports in Steering_Panda_Status."""
  with open(FW_PATH, "rb") as f:
    return int(FW_BUILD_RE.search(f.read()).group(1), 16)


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


def flash_subaru_long() -> None:
  if not _is_subaru():
    return

  # the internal panda is on SPI, so a Red Panda on USB is an external one
  for serial in Panda.usb_list():
    try:
      with Panda(serial) as panda:
        if panda.get_type() == Panda.HW_TYPE_RED_PANDA and _flash_panda(panda):
          set_offroad_alert("Offroad_SubaruRedPandaUpdated", True)
    except Exception as e:
      cloudlog.exception(f"Failed to flash Subaru Red Panda {serial}")
      set_offroad_alert("Offroad_SubaruRedPandaUpdateFailed", True, str(e))


if __name__ == '__main__':
  flash_subaru_long()
