import subprocess
import unittest
from unittest import mock

from panda import Panda
from openpilot.sunnypilot.selfdrive.pandad import subaru_long_flasher
from openpilot.sunnypilot.selfdrive.pandad.subaru_long_flasher import FW_PATH, flash_subaru_long, get_fw_build

IMAGE_SIG = Panda.get_signature_from_firmware(FW_PATH)
OTHER_SIG = bytes(len(IMAGE_SIG))


class FakePanda:
  def __init__(self, hw_type=Panda.HW_TYPE_RED_PANDA, release_bootloader=False, dfu=False):
    self.hw_type = hw_type
    self.release_bootloader = release_bootloader
    self.dfu = dfu
    self.signature = OTHER_SIG
    self.bootstub = False
    self.recovers = True

  def __enter__(self):
    return self

  def __exit__(self, *args):
    pass

  def get_usb_serial(self):
    return "red"

  def get_type(self):
    return self.hw_type

  def up_to_date(self, fn):
    return self.signature == Panda.get_signature_from_firmware(fn)

  def flash(self, fn):
    self.bootstub = self.release_bootloader
    if not self.bootstub:
      self.signature = Panda.get_signature_from_firmware(fn)

  def recover(self):
    self.release_bootloader = not self.recovers
    return self.recovers


class FakeUsb:
  """Stands in for the Panda class with one panda on USB."""
  HW_TYPE_RED_PANDA = Panda.HW_TYPE_RED_PANDA

  def __init__(self, panda):
    self.panda = panda

  def usb_list(self):
    return [] if self.panda.dfu else [self.panda.get_usb_serial()]

  def __call__(self, serial):
    return self.panda


class FakeDfu:
  """Stands in for the PandaDFU class: writing the bootloader brings the panda back in its bootstub."""
  def __init__(self, panda):
    self.panda = panda

  def usb_list(self):
    return ["dfu"] if self.panda.dfu else []

  def __call__(self, serial):
    return self

  def recover(self):
    self.panda.dfu = False
    self.panda.bootstub = True


class TestSubaruLongFlasher(unittest.TestCase):
  def connect(self, subaru=True, **kwargs):
    panda = FakePanda(**kwargs)
    self.alert = mock.Mock()
    self.child = mock.Mock(side_effect=lambda *args, **kwargs: subaru_long_flasher._flash_all())
    patches = (
      (subaru_long_flasher, "Panda", FakeUsb(panda)),
      (subaru_long_flasher, "PandaDFU", FakeDfu(panda)),
      (subaru_long_flasher, "_is_subaru", mock.Mock(return_value=subaru)),
      (subaru_long_flasher, "set_offroad_alert", self.alert),
      (subaru_long_flasher.subprocess, "run", self.child),
      (subaru_long_flasher.time, "sleep", mock.Mock()),
    )
    for target, name, value in patches:
      patcher = mock.patch.object(target, name, value)
      patcher.start()
      self.addCleanup(patcher.stop)
    return panda

  def test_fw_build(self):
    self.assertTrue(0 < get_fw_build() <= 0xFFFF)

  def test_flash(self):
    for state in ({}, {"release_bootloader": True}, {"dfu": True}):
      with self.subTest(state=state):
        panda = self.connect(**state)
        flash_subaru_long()
        self.assertEqual((panda.dfu, panda.bootstub, panda.signature), (False, False, IMAGE_SIG))
        self.alert.assert_called_once_with("Offroad_SubaruRedPandaUpdated", True)

  def test_flash_failed(self):
    panda = self.connect(release_bootloader=True)
    panda.recovers = False
    flash_subaru_long()
    self.alert.assert_called_once_with("Offroad_SubaruRedPandaUpdateFailed", True, "bootloader not replaced")

  def test_flash_timeout(self):
    self.connect()
    self.child.side_effect = subprocess.TimeoutExpired("flasher", 1)
    flash_subaru_long()
    self.alert.assert_called_once_with("Offroad_SubaruRedPandaUpdateFailed", True, "timed out")

  def test_other_panda(self):
    for hw_type in (Panda.HW_TYPE_BODY, Panda.HW_TYPE_DOS):
      with self.subTest(hw_type=hw_type):
        panda = self.connect(hw_type=hw_type)
        flash_subaru_long()
        self.assertEqual(panda.signature, OTHER_SIG)

  def test_other_brand(self):
    panda = self.connect(subaru=False)
    flash_subaru_long()
    self.assertEqual(panda.signature, OTHER_SIG)
