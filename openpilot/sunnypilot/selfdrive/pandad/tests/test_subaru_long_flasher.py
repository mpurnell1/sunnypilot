import subprocess
import threading
import unittest
from unittest import mock

from panda import Panda
from openpilot.sunnypilot.selfdrive.pandad import subaru_long_flasher
from openpilot.sunnypilot.selfdrive.pandad.subaru_long_flasher import DFU_USB_ID, FW_PATH, RedPandaFlasher, get_fw_build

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
    self.devnum = 2

  def usb_state(self):
    vendor_id, product_id = DFU_USB_ID if self.dfu else (0x3801, 0xddcc)
    return [{"vendorId": vendor_id, "productId": product_id, "bcdDevice": self.hw_type[0] << 8, "serial": "red", "busnum": 3, "devnum": self.devnum}]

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
    self.devnum += 1
    self.bootstub = self.release_bootloader
    if not self.bootstub:
      self.signature = Panda.get_signature_from_firmware(fn)

  def recover(self):
    self.release_bootloader = not self.recovers
    return self.recovers


class FakeUsb:
  """Stands in for the Panda class with one panda on USB."""
  HW_TYPE_RED_PANDA, USB_VIDS, USB_PIDS = Panda.HW_TYPE_RED_PANDA, Panda.USB_VIDS, Panda.USB_PIDS

  def __init__(self, panda):
    self.panda = panda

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
    self.panda.devnum += 1
    self.panda.bootstub = True


class TestRedPandaFlasher(unittest.TestCase):
  def connect(self, subaru=True, **kwargs):
    panda = FakePanda(**kwargs)
    self.alerts = {}
    self.child = mock.Mock(side_effect=self.run_child)
    patches = (
      (subaru_long_flasher, "Panda", FakeUsb(panda)),
      (subaru_long_flasher, "PandaDFU", FakeDfu(panda)),
      (subaru_long_flasher, "get_usb_state", panda.usb_state),
      (subaru_long_flasher, "_is_subaru", mock.Mock(return_value=subaru)),
      (subaru_long_flasher, "set_offroad_alert", lambda alert, show, text=None: self.alerts.update({alert: (show, text)})),
      (subaru_long_flasher.subprocess, "run", self.child),
    )
    for target, name, value in patches:
      patcher = mock.patch.object(target, name, value)
      patcher.start()
      self.addCleanup(patcher.stop)
    return panda

  def run_child(self, *args, **kwargs):
    try:
      subaru_long_flasher._flash_all()
    except Exception as e:
      return mock.Mock(returncode=1, stdout=f"Traceback\n{type(e).__name__}: {e}\n")
    return mock.Mock(returncode=0, stdout="")

  def update(self, flasher, panda, car_off=True, n=1):
    for _ in range(n):
      flasher.update(car_off, panda.usb_state())
      if flasher.thread is not None:
        flasher.thread.join()

  def test_fw_build(self):
    self.assertTrue(0 < get_fw_build() <= 0xFFFF)

  def test_flash(self):
    for state in ({}, {"release_bootloader": True}, {"dfu": True}):
      with self.subTest(state=state):
        panda = self.connect(**state)
        self.update(RedPandaFlasher(), panda, n=10)
        self.assertEqual((panda.dfu, panda.bootstub, panda.signature), (False, False, IMAGE_SIG))
        self.assertEqual(self.alerts, {"Offroad_SubaruRedPandaUpdated": (True, None), "Offroad_SubaruRedPandaUpdate": (False, None),
                                       "Offroad_SubaruRedPandaUpdateFailed": (False, None)})

  def test_hotplug(self):
    panda, flasher = self.connect(), RedPandaFlasher()
    flasher.update(True, [])
    self.assertEqual(self.child.call_count, 0)
    # the flash resets the panda, so its new device number is looked at once more
    self.update(flasher, panda, n=10)
    self.assertEqual((panda.signature, self.child.call_count), (IMAGE_SIG, 2))
    panda.devnum += 1
    self.update(flasher, panda, n=10)
    self.assertEqual(self.child.call_count, 3)

  def test_car_on(self):
    panda, flasher = self.connect(), RedPandaFlasher()
    self.update(flasher, panda, car_off=False)
    self.assertEqual(panda.signature, OTHER_SIG)
    self.update(flasher, panda)
    self.assertEqual(panda.signature, IMAGE_SIG)

  def test_flash_failed(self):
    panda, flasher = self.connect(release_bootloader=True), RedPandaFlasher()
    panda.recovers = False
    self.update(flasher, panda, n=10)
    self.assertEqual(self.alerts, {"Offroad_SubaruRedPandaUpdateFailed": (True, "AssertionError: bootloader not replaced")})
    self.assertEqual(self.child.call_count, RedPandaFlasher.MAX_FAILURES)

  def test_flash_timeout(self):
    panda = self.connect()
    self.child.side_effect = subprocess.TimeoutExpired("flasher", 1)
    self.update(RedPandaFlasher(), panda)
    self.assertEqual(self.alerts, {"Offroad_SubaruRedPandaUpdateFailed": (True, "timed out")})

  def test_flashing(self):
    panda, flasher = self.connect(), RedPandaFlasher()
    release = threading.Event()
    self.child.side_effect = lambda *args, **kwargs: release.wait(10) and self.run_child()
    flasher.update(True, panda.usb_state())
    self.assertTrue(flasher.flashing)
    release.set()
    assert flasher.thread is not None
    flasher.thread.join()
    self.assertFalse(flasher.flashing)

  def test_other_panda(self):
    for hw_type in (Panda.HW_TYPE_BODY, Panda.HW_TYPE_DOS):
      with self.subTest(hw_type=hw_type):
        panda = self.connect(hw_type=hw_type)
        self.update(RedPandaFlasher(), panda)
        self.assertEqual(self.child.call_count, 0)

  def test_other_brand(self):
    panda = self.connect(subaru=False)
    self.update(RedPandaFlasher(), panda)
    self.assertEqual(self.child.call_count, 0)
