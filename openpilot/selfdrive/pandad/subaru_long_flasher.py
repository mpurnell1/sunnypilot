#!/usr/bin/env python3
import os
import re
import time

from openpilot.cereal import messaging
from opendbc.car.structs import car
from panda import Panda, PandaDFU
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog

FW_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "subaru_long_fw.bin.signed")
FW_BUILD_RE = re.compile(rb"SUBARU-STEERING-v\d+-([0-9A-F]{4})\x00")


def get_fw_build() -> int:
  """The build number a Red Panda running this image reports in Steering_Panda_Status."""
  with open(FW_PATH, "rb") as f:
    return int(FW_BUILD_RE.search(f.read()).group(1), 16)


def _is_subaru() -> bool:
  CP_bytes = Params().get("CarParamsPersistent")
  return CP_bytes is not None and messaging.log_from_bytes(CP_bytes, car.CarParams).brand == "subaru"


def _flash_panda(panda: Panda) -> None:
  serial = panda.get_usb_serial()
  if not panda.bootstub and panda.up_to_date(fn=FW_PATH):
    cloudlog.info(f"Subaru Red Panda {serial} already up to date")
    return

  cloudlog.info(f"Flashing Subaru Red Panda {serial}")
  panda.flash(fn=FW_PATH)
  if panda.bootstub:
    # a factory Red Panda's release bootloader refuses this image's debug signature
    assert panda.recover(), "bootloader not replaced"
    panda.flash(fn=FW_PATH)
  assert not panda.bootstub and panda.up_to_date(fn=FW_PATH), "image not running after flash"
  cloudlog.info(f"Successfully flashed Subaru Red Panda {serial}")


def flash_subaru_long() -> None:
  if not _is_subaru():
    return

  try:
    # the internal panda is on SPI, so a panda in DFU mode on USB is a Red Panda held there by its button
    for serial in PandaDFU.usb_list():
      cloudlog.info(f"Subaru Red Panda in DFU mode found, flashing recovery {serial}")
      PandaDFU(serial).recover()
      time.sleep(1)
  except Exception:
    cloudlog.exception("Failed to recover Subaru Red Panda")

  for serial in Panda.usb_list():
    try:
      with Panda(serial) as panda:
        if panda.get_type() == Panda.HW_TYPE_RED_PANDA:
          _flash_panda(panda)
    except Exception:
      cloudlog.exception(f"Failed to flash Subaru Red Panda {serial}")


if __name__ == '__main__':
  flash_subaru_long()
