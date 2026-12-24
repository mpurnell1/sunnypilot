import os
import tempfile
import unittest

from openpilot.sunnypilot.selfdrive.pandad.subaru_long_flasher import (
  FW_PATH,
  HW_TYPE_RED_PANDA,
  SubaruRedPandaMonitor,
  flash_subaru_long,
  get_fw_build_from_firmware,
  read_seen_red_panda_fw_build,
  record_seen_red_panda_fw_build,
)

FAKE_SIG = b"\xAB" * 128
OLD_SIG = b"\x11" * 128


class FakePanda:
  usb_serials: list[str] = []
  instances: dict[str, "MockDevice"] = {}
  usb_list_calls: int = 0
  open_calls: int = 0

  def __init__(self, serial: str):
    type(self).open_calls += 1
    self._delegate = self.instances[serial]

  def __getattr__(self, name):
    return getattr(self._delegate, name)

  @classmethod
  def reset_counters(cls):
    cls.usb_list_calls = 0
    cls.open_calls = 0

  @classmethod
  def usb_list(cls) -> list[str]:
    cls.usb_list_calls += 1
    return list(cls.usb_serials)

  @classmethod
  def get_signature_from_firmware(cls, _path: str) -> bytes:
    return FAKE_SIG


class FakePandaDFU:
  """One Red Panda held in DFU mode: writing its bootloader brings it back as a panda in its bootstub."""
  usb_serials: list[str] = []

  def __init__(self, serial: str):
    self.serial = serial

  @classmethod
  def usb_list(cls) -> list[str]:
    return list(cls.usb_serials)

  def recover(self):
    type(self).usb_serials = []
    FakePanda.instances["RED1"] = MockDevice("RED1", HW_TYPE_RED_PANDA, False, OLD_SIG, bootstub=True)
    FakePanda.usb_serials = ["RED1"]


class MockDevice:
  def __init__(
    self,
    serial: str,
    hw_type: bytes,
    internal: bool,
    sig: bytes,
    release_bootstub: bool = False,
    recover_ok: bool = True,
    bootstub: bool = False,
  ):
    self.serial = serial
    self.hw_type = hw_type
    self.internal = internal
    self.sig = sig
    self.release_bootstub = release_bootstub
    self.recover_ok = recover_ok
    self.bootstub = bootstub
    self.flash_calls = 0
    self.recover_calls = 0
    self.closed = False

  def get_usb_serial(self) -> str:
    return self.serial

  def get_type(self) -> bytes:
    return self.hw_type

  def is_internal(self) -> bool:
    return self.internal

  def get_signature(self) -> bytes:
    return self.sig

  def flash(self, fn=None):
    self.flash_calls += 1
    if self.release_bootstub:
      self.bootstub = True
    else:
      self.bootstub = False
      self.sig = FAKE_SIG

  def recover(self, reset=True):
    assert reset is True
    self.recover_calls += 1
    if not self.recover_ok:
      return False
    self.release_bootstub = False
    self.bootstub = True
    return True

  def close(self):
    self.closed = True


class TestSubaruLongFlasher(unittest.TestCase):
  def setUp(self):
    FakePanda.reset_counters()
    self.tmp = tempfile.NamedTemporaryFile(delete=False)
    self.tmp.write(b"fakefw")
    self.tmp.close()

  def tearDown(self):
    os.unlink(self.tmp.name)

  def _run(self, serials):
    logs = []
    return flash_subaru_long(
      serials,
      fw_path=self.tmp.name,
      panda_cls=FakePanda,
      log_info=logs.append,
      log_error=logs.append,
      log_exception=logs.append,
    ), logs

  def test_skip_internal_and_non_red(self):
    tres = MockDevice("SPI0", b"\x09", True, OLD_SIG)
    blk = MockDevice("BLK1", b"\x03", False, OLD_SIG)
    FakePanda.usb_serials = ["BLK1"]
    FakePanda.instances = {"SPI0": tres, "BLK1": blk}
    flashed, _ = self._run(["SPI0", "BLK1"])
    self.assertEqual(flashed, [])
    self.assertEqual(tres.flash_calls, 0)
    self.assertEqual(blk.flash_calls, 0)
    self.assertTrue(blk.closed)

  def test_skip_up_to_date(self):
    red = MockDevice("RED1", HW_TYPE_RED_PANDA, False, FAKE_SIG)
    FakePanda.usb_serials = ["RED1"]
    FakePanda.instances = {"RED1": red}
    flashed, _ = self._run(["RED1"])
    self.assertEqual(flashed, [])
    self.assertEqual(red.flash_calls, 0)
    self.assertTrue(red.closed)

  def test_flash_dev_bootstub(self):
    red = MockDevice("RED1", HW_TYPE_RED_PANDA, False, OLD_SIG, release_bootstub=False)
    FakePanda.usb_serials = ["RED1"]
    FakePanda.instances = {"RED1": red}
    flashed, _ = self._run(["RED1"])
    self.assertEqual(flashed, ["RED1"])
    self.assertEqual(red.flash_calls, 1)
    self.assertEqual(red.recover_calls, 0)
    self.assertFalse(red.bootstub)
    self.assertEqual(red.sig, FAKE_SIG)

  def test_recover_release_bootstub(self):
    red = MockDevice("RED2", HW_TYPE_RED_PANDA, False, OLD_SIG, release_bootstub=True)
    FakePanda.usb_serials = ["RED2"]
    FakePanda.instances = {"RED2": red}
    flashed, _ = self._run(["RED2"])
    self.assertEqual(flashed, ["RED2"])
    self.assertEqual(red.flash_calls, 2)
    self.assertEqual(red.recover_calls, 1)
    self.assertFalse(red.bootstub)
    self.assertEqual(red.sig, FAKE_SIG)

  def test_recover_failure(self):
    red = MockDevice("RED3", HW_TYPE_RED_PANDA, False, OLD_SIG, release_bootstub=True, recover_ok=False)
    FakePanda.usb_serials = ["RED3"]
    FakePanda.instances = {"RED3": red}
    flashed, _ = self._run(["RED3"])
    self.assertEqual(flashed, [])
    self.assertEqual(red.flash_calls, 1)
    self.assertEqual(red.recover_calls, 1)
    self.assertTrue(red.closed)


class TestSubaruRedPandaMonitor(unittest.TestCase):
  def setUp(self):
    FakePanda.reset_counters()
    self.tmp = tempfile.NamedTemporaryFile(delete=False)
    FakePandaDFU.usb_serials = []
    self.tmp.write(b"fakefw\x00SUBARU-STEERING-v1-BEEF\x00tail")
    self.tmp.close()
    self.state_dir = tempfile.TemporaryDirectory()
    self.state_path = os.path.join(self.state_dir.name, "subaru_red_panda_fw_build")

  def tearDown(self):
    os.unlink(self.tmp.name)
    self.state_dir.cleanup()

  def _make_monitor(self, offroad_ref):
    return SubaruRedPandaMonitor(
      fw_path=self.tmp.name,
      state_path=self.state_path,
      panda_cls=FakePanda,
      panda_dfu_cls=FakePandaDFU,
      is_offroad_fn=lambda: offroad_ref[0],
      log_info=lambda _: None,
      log_error=lambda _: None,
      log_exception=lambda _: None,
    )

  def test_detect_unflashed_and_cache_probe(self):
    offroad = [True]
    red = MockDevice("RED1", HW_TYPE_RED_PANDA, False, OLD_SIG, release_bootstub=True)
    FakePanda.usb_serials = ["RED1"]
    FakePanda.instances = {"RED1": red}
    mon = self._make_monitor(offroad)

    snap = mon.poll_once()
    self.assertEqual(snap.state, "needs_flash")
    self.assertEqual(snap.pending_serials, ("RED1",))
    self.assertEqual(FakePanda.open_calls, 1)

    # Second poll uses cached result without reopening USB
    snap = mon.poll_once()
    self.assertEqual(snap.state, "needs_flash")
    self.assertEqual(FakePanda.open_calls, 1)

    # Flash succeeds (including release bootstub recovery) and clears alert
    self.assertTrue(mon.start_flash(synchronous=True))
    snap = mon.snapshot()
    self.assertEqual(snap.state, "idle")
    self.assertEqual(snap.pending_serials, ())
    self.assertEqual(red.sig, FAKE_SIG)

    # Subsequent polls while still plugged in stay quiet and do not reopen USB
    opens_after_flash = FakePanda.open_calls
    self.assertEqual(mon.poll_once().state, "idle")
    self.assertEqual(FakePanda.open_calls, opens_after_flash)

  def test_dfu_repair(self):
    FakePanda.usb_serials = []
    FakePanda.instances = {}
    FakePandaDFU.usb_serials = ["DFU1"]
    mon = self._make_monitor([True])

    snap = mon.poll_once()
    self.assertEqual((snap.state, snap.pending_serials), ("needs_flash", ("dfu:DFU1",)))

    self.assertTrue(mon.start_flash(synchronous=True))
    self.assertEqual(mon.snapshot().state, "idle")
    red = FakePanda.instances["RED1"]
    self.assertEqual((red.sig, red.bootstub), (FAKE_SIG, False))
    self.assertEqual(mon.poll_once().state, "idle")

  def test_already_flashed_is_silent(self):
    red = MockDevice("RED1", HW_TYPE_RED_PANDA, False, FAKE_SIG)
    FakePanda.usb_serials = ["RED1"]
    FakePanda.instances = {"RED1": red}
    mon = self._make_monitor([True])

    snap = mon.poll_once()
    self.assertEqual(snap.state, "idle")
    self.assertEqual(snap.pending_serials, ())

  def test_bootstub_triggers_needs_flash(self):
    red = MockDevice("RED1", HW_TYPE_RED_PANDA, False, FAKE_SIG, bootstub=True)
    FakePanda.usb_serials = ["RED1"]
    FakePanda.instances = {"RED1": red}
    mon = self._make_monitor([True])

    snap = mon.poll_once()
    self.assertEqual(snap.state, "needs_flash")

  def test_unplug_clears_alert(self):
    red = MockDevice("RED1", HW_TYPE_RED_PANDA, False, OLD_SIG)
    FakePanda.usb_serials = ["RED1"]
    FakePanda.instances = {"RED1": red}
    mon = self._make_monitor([True])

    self.assertEqual(mon.poll_once().state, "needs_flash")
    FakePanda.usb_serials = []
    self.assertEqual(mon.poll_once().state, "idle")

  def test_onroad_skips_usb_completely(self):
    red = MockDevice("RED1", HW_TYPE_RED_PANDA, False, OLD_SIG)
    FakePanda.usb_serials = ["RED1"]
    FakePanda.instances = {"RED1": red}
    mon = self._make_monitor([False])

    snap = mon.poll_once()
    self.assertEqual(snap.state, "idle")
    self.assertEqual(FakePanda.usb_list_calls, 0)
    self.assertEqual(FakePanda.open_calls, 0)

  def test_flash_error_and_retry(self):
    red = MockDevice("RED3", HW_TYPE_RED_PANDA, False, OLD_SIG, release_bootstub=True, recover_ok=False)
    FakePanda.usb_serials = ["RED3"]
    FakePanda.instances = {"RED3": red}
    mon = self._make_monitor([True])

    self.assertEqual(mon.poll_once().state, "needs_flash")
    self.assertTrue(mon.start_flash(synchronous=True))
    snap = mon.snapshot()
    self.assertEqual(snap.state, "error")
    self.assertEqual(snap.pending_serials, ("RED3",))

    red.recover_ok = True
    self.assertTrue(mon.start_flash(synchronous=True))
    self.assertEqual(mon.snapshot().state, "idle")

  def test_fw_build_extraction(self):
    self.assertEqual(get_fw_build_from_firmware(self.tmp.name), 0xBEEF)
    bundled_build = get_fw_build_from_firmware(FW_PATH)
    assert bundled_build is not None
    self.assertGreater(bundled_build, 0)

  def test_can_outdated_build_triggers_update_available_and_clears_on_flash(self):
    FakePanda.usb_serials = []
    FakePanda.instances = {}
    offroad = [True]
    mon = self._make_monitor(offroad)

    # Matching build stays silent
    record_seen_red_panda_fw_build(0xBEEF, state_path=self.state_path)
    self.assertEqual(mon.poll_once().state, "idle")

    # Older CAN-seen build surfaces update_available offroad, stays idle onroad
    record_seen_red_panda_fw_build(0x1111, state_path=self.state_path)
    self.assertEqual(mon.poll_once().state, "update_available")
    offroad[0] = False
    self.assertEqual(mon.poll_once().state, "idle")
    offroad[0] = True
    self.assertEqual(mon.poll_once().state, "update_available")

    # Plugging Red Panda into USB upgrades to needs_flash; flashing clears both
    red = MockDevice("RED1", HW_TYPE_RED_PANDA, False, OLD_SIG)
    FakePanda.usb_serials = ["RED1"]
    FakePanda.instances = {"RED1": red}
    self.assertEqual(mon.poll_once().state, "needs_flash")
    self.assertTrue(mon.start_flash(synchronous=True))
    self.assertEqual(mon.snapshot().state, "idle")
    self.assertEqual(read_seen_red_panda_fw_build(state_path=self.state_path), 0xBEEF)
    FakePanda.usb_serials = []
    self.assertEqual(mon.poll_once().state, "idle")

  def test_plugging_up_to_date_usb_panda_clears_update_available(self):
    record_seen_red_panda_fw_build(0x1111, state_path=self.state_path)
    red = MockDevice("RED1", HW_TYPE_RED_PANDA, False, FAKE_SIG)
    FakePanda.usb_serials = ["RED1"]
    FakePanda.instances = {"RED1": red}
    mon = self._make_monitor([True])

    self.assertEqual(mon.poll_once().state, "idle")
    self.assertEqual(read_seen_red_panda_fw_build(state_path=self.state_path), 0xBEEF)


if __name__ == "__main__":
  unittest.main()
