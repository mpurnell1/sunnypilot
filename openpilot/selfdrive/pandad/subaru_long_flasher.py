#!/usr/bin/env python3
"""Offroad detector and user-confirmed flasher for the external Red Panda that steers a gen2 Subaru.

Only targets USB-connected external STM32H7 Red Pandas (HW_TYPE_RED_PANDA = b'\\x07');
internal SPI Tres/Cuatro pandas are skipped. Flashing is always user-initiated
from the offroad notification (or manual CLI invocation), never silent at boot.

Also compares the 16-bit Fw_Build reported over CAN in Steering_Panda_Status
against the build ID embedded in subaru_long_fw.bin.signed so an out-of-date
in-car Red Panda surfaces an offroad update reminder before USB is connected.
"""
from __future__ import annotations

import os
import re
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass

FW_FILENAME = "subaru_long_fw.bin.signed"
FW_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), FW_FILENAME)
HW_TYPE_RED_PANDA = b"\x07"
MONITOR_POLL_INTERVAL = 3.0
# a Red Panda with no working bootloader, held in DFU mode by its button
DFU_PREFIX = "dfu:"
DFU_REPAIR_TIMEOUT = 15.0
_FW_BUILD_RE = re.compile(rb"SUBARU-STEERING-v\d+-([0-9A-Fa-f]{4})\x00")


def _default_state_path() -> str:
  try:
    from openpilot.common.hardware.hw import Paths
    return os.path.join(Paths.comma_home(), "subaru_red_panda_fw_build")
  except ImportError:
    return os.path.expanduser("~/.comma/stats/subaru_red_panda_fw_build")


def get_fw_build_from_firmware(fw_path: str = FW_PATH) -> int | None:
  if not os.path.isfile(fw_path):
    return None
  with open(fw_path, "rb") as f:
    match = _FW_BUILD_RE.search(f.read())
  return int(match.group(1), 16) if match else None


def record_seen_red_panda_fw_build(fw_build: int, *, state_path: str | None = None) -> None:
  if not (0 < fw_build <= 0xFFFF):
    return
  path = state_path or _default_state_path()
  try:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}"
    with open(tmp_path, "w", encoding="utf-8") as f:
      f.write(f"{fw_build:04X}\n")
    os.replace(tmp_path, path)
  except OSError:
    pass


def read_seen_red_panda_fw_build(*, state_path: str | None = None) -> int | None:
  path = state_path or _default_state_path()
  try:
    with open(path, encoding="utf-8") as f:
      val = int(f.read().strip(), 16)
    return val if 0 < val <= 0xFFFF else None
  except (OSError, ValueError):
    return None


_params_instance = None


def _default_is_offroad() -> bool:
  global _params_instance
  if _params_instance is None:
    from openpilot.common.params import Params
    _params_instance = Params()
  return _params_instance.get_bool("IsOffroad")


def _default_loggers(
  log_info: Callable[[str], None] | None,
  log_error: Callable[[str], None] | None,
  log_exception: Callable[[str], None] | None,
) -> tuple[Callable[[str], None], Callable[[str], None], Callable[[str], None]]:
  if log_info is None or log_error is None or log_exception is None:
    try:
      from openpilot.common.swaglog import cloudlog
      log_info = log_info or cloudlog.info
      log_error = log_error or cloudlog.error
      log_exception = log_exception or cloudlog.exception
    except ImportError:
      log_info = log_info or print
      log_error = log_error or print
      log_exception = log_exception or print
  return log_info, log_error, log_exception


def _is_red_panda_up_to_date(panda, expected_sig: bytes) -> bool:
  return (not panda.bootstub) and (panda.get_signature() == expected_sig)


def _flash_red_panda(panda, fw_path: str, expected_sig: bytes, log_info: Callable[[str], None]) -> bool:
  serial = panda.get_usb_serial()

  if _is_red_panda_up_to_date(panda, expected_sig):
    log_info(f"Subaru Red Panda {serial} already up to date")
    return False

  log_info(f"Flashing Subaru Red Panda {serial}")
  panda.flash(fn=fw_path)

  # Factory Red Pandas ship with a release bootstub that rejects debug-signed
  # firmware; recover() installs the ALLOW_DEBUG H7 bootstub once.
  if panda.bootstub:
    log_info(f"Red Panda {serial} stayed in bootstub; installing ALLOW_DEBUG H7 bootstub via recover()")
    if not panda.recover(reset=True):
      raise RuntimeError(f"Red Panda {serial} failed DFU recovery")
    panda.flash(fn=fw_path)

  if panda.bootstub:
    raise RuntimeError(f"Red Panda {serial} remained in bootstub after recover + flash")

  actual_sig = panda.get_signature()
  if actual_sig != expected_sig:
    raise RuntimeError(f"Red Panda {serial} signature mismatch after flash: got {actual_sig.hex()[:16]}, expected {expected_sig.hex()[:16]}")

  log_info(f"Successfully flashed Subaru Red Panda {serial}")
  return True


def _repair_dfu(dfu_serial: str, panda_cls, panda_dfu_cls, log_info: Callable[[str], None]) -> str:
  """Write the bootloader to a Red Panda in DFU mode and return the serial it comes back with."""
  before = set(panda_cls.usb_list())
  log_info(f"Repairing the bootloader of Red Panda {dfu_serial}")
  panda_dfu_cls(dfu_serial).recover()
  deadline = time.monotonic() + DFU_REPAIR_TIMEOUT
  while time.monotonic() < deadline:
    back = sorted(set(panda_cls.usb_list()) - before)
    if back:
      return back[0]
    time.sleep(0.2)
  raise RuntimeError(f"Red Panda {dfu_serial} did not come back after its bootloader was written")


def flash_subaru_long(
  panda_serials: Iterable[str],
  *,
  fw_path: str = FW_PATH,
  panda_cls=None,
  panda_dfu_cls=None,
  log_info: Callable[[str], None] | None = None,
  log_error: Callable[[str], None] | None = None,
  log_exception: Callable[[str], None] | None = None,
  raise_on_error: bool = False,
) -> list[str]:
  """Flash connected external USB Red Panda(s) with Subaru Red Panda firmware.

  Returns the list of serials that were freshly flashed.
  """
  if panda_cls is None:
    from panda import Panda
    panda_cls = Panda

  log_info, log_error, log_exception = _default_loggers(log_info, log_error, log_exception)

  if not os.path.isfile(fw_path):
    log_error(f"Subaru Red Panda firmware not found at {fw_path}")
    return []

  expected_sig = panda_cls.get_signature_from_firmware(fw_path)
  serials = []
  for serial in panda_serials:
    if serial.startswith(DFU_PREFIX):
      try:
        serials.append(_repair_dfu(serial[len(DFU_PREFIX):], panda_cls, panda_dfu_cls, log_info))
      except Exception:
        log_exception(f"Failed to repair Red Panda {serial}")
        if raise_on_error:
          raise
    else:
      serials.append(serial)
  usb_serials = set(panda_cls.usb_list())
  flashed: list[str] = []

  for serial in serials:
    if serial not in usb_serials:
      continue
    panda = panda_cls(serial)
    try:
      if panda.get_type() == HW_TYPE_RED_PANDA and not panda.is_internal():
        if _flash_red_panda(panda, fw_path, expected_sig, log_info):
          flashed.append(serial)
    except Exception:
      log_exception(f"Failed to flash Subaru Red Panda {serial}")
      if raise_on_error:
        raise
    finally:
      panda.close()

  return flashed


@dataclass(frozen=True)
class RedPandaMonitorSnapshot:
  state: str  # "idle" | "update_available" | "needs_flash" | "flashing" | "error"
  pending_serials: tuple[str, ...]
  error_msg: str = ""


class SubaruRedPandaMonitor:
  """Offroad-only USB detector and non-blocking flasher for external Red Pandas."""

  def __init__(
    self,
    *,
    fw_path: str = FW_PATH,
    state_path: str | None = None,
    panda_cls=None,
    panda_dfu_cls=None,
    is_offroad_fn: Callable[[], bool] | None = None,
    poll_interval: float = MONITOR_POLL_INTERVAL,
    log_info: Callable[[str], None] | None = None,
    log_error: Callable[[str], None] | None = None,
    log_exception: Callable[[str], None] | None = None,
  ):
    self._fw_path = fw_path
    self._state_path = state_path
    self._panda_cls = panda_cls
    self._panda_dfu_cls = panda_dfu_cls
    self._is_offroad_fn = is_offroad_fn or _default_is_offroad
    self._poll_interval = poll_interval
    self._log_info, self._log_error, self._log_exception = _default_loggers(log_info, log_error, log_exception)

    self._lock = threading.Lock()
    # Maps connected USB serial -> "needs_flash" | "up_to_date" | "ignore"
    self._checked: dict[str, str] = {}
    self._state = "idle"
    self._pending_serials: tuple[str, ...] = ()
    self._error_msg = ""
    self._started = False
    self._expected_sig: bytes | None = None
    self._expected_fw_build_loaded = False
    self._expected_fw_build: int | None = None

  def _get_panda_cls(self):
    if self._panda_cls is None:
      from panda import Panda
      self._panda_cls = Panda
    return self._panda_cls

  def _get_panda_dfu_cls(self):
    if self._panda_dfu_cls is None:
      from panda import PandaDFU
      self._panda_dfu_cls = PandaDFU
    return self._panda_dfu_cls

  def _dfu_serials(self) -> list[str]:
    try:
      return [DFU_PREFIX + s for s in self._get_panda_dfu_cls().usb_list()]
    except Exception:
      return []

  def _get_expected_sig(self) -> bytes | None:
    if self._expected_sig is not None:
      return self._expected_sig
    if not os.path.isfile(self._fw_path):
      return None
    self._expected_sig = self._get_panda_cls().get_signature_from_firmware(self._fw_path)
    return self._expected_sig

  def _get_expected_fw_build(self) -> int | None:
    if not self._expected_fw_build_loaded:
      self._expected_fw_build = get_fw_build_from_firmware(self._fw_path)
      self._expected_fw_build_loaded = True
    return self._expected_fw_build

  def _has_can_update_available(self) -> bool:
    expected = self._get_expected_fw_build()
    if expected is None:
      return False
    seen = read_seen_red_panda_fw_build(state_path=self._state_path)
    return (seen is not None) and (seen != expected)

  def _mark_up_to_date_recorded(self) -> None:
    expected = self._get_expected_fw_build()
    if expected is not None and read_seen_red_panda_fw_build(state_path=self._state_path) != expected:
      record_seen_red_panda_fw_build(expected, state_path=self._state_path)

  def start(self) -> None:
    with self._lock:
      if self._started:
        return
      self._started = True
    threading.Thread(target=self._poll_loop, name="subaru_red_panda_monitor", daemon=True).start()

  def snapshot(self) -> RedPandaMonitorSnapshot:
    with self._lock:
      return RedPandaMonitorSnapshot(self._state, self._pending_serials, self._error_msg)

  def _probe_serial(self, serial: str, expected_sig: bytes) -> str | None:
    panda_cls = self._get_panda_cls()
    panda = None
    try:
      panda = panda_cls(serial)
      if panda.get_type() != HW_TYPE_RED_PANDA or panda.is_internal():
        return "ignore"
      return "up_to_date" if _is_red_panda_up_to_date(panda, expected_sig) else "needs_flash"
    except Exception:
      return None
    finally:
      if panda is not None:
        panda.close()

  def poll_once(self) -> RedPandaMonitorSnapshot:
    with self._lock:
      if self._state == "flashing":
        return RedPandaMonitorSnapshot(self._state, self._pending_serials, self._error_msg)

    if not self._is_offroad_fn():
      with self._lock:
        if self._state != "flashing":
          self._pending_serials = ()
          self._state = "idle"
          self._error_msg = ""
        return RedPandaMonitorSnapshot(self._state, self._pending_serials, self._error_msg)

    expected_sig = self._get_expected_sig()
    if expected_sig is None:
      return self.snapshot()

    try:
      usb_serials = set(self._get_panda_cls().usb_list())
    except Exception:
      usb_serials = set()

    with self._lock:
      stale = [s for s in self._checked if s not in usb_serials]
      for s in stale:
        del self._checked[s]
      unknown = sorted(s for s in usb_serials if s not in self._checked)

    probed: dict[str, str] = {}
    for serial in unknown:
      res = self._probe_serial(serial, expected_sig)
      if res is not None:
        probed[serial] = res

    if any(v == "up_to_date" for v in probed.values()):
      self._mark_up_to_date_recorded()

    can_update = self._has_can_update_available()
    dfu_serials = self._dfu_serials()

    with self._lock:
      if self._state == "flashing":
        return RedPandaMonitorSnapshot(self._state, self._pending_serials, self._error_msg)
      self._checked.update(probed)
      pending = tuple(sorted(s for s in usb_serials if self._checked.get(s) == "needs_flash")) + tuple(dfu_serials)
      self._pending_serials = pending
      if pending:
        if self._state != "error":
          self._state = "needs_flash"
      elif can_update:
        self._state = "update_available"
        self._error_msg = ""
      else:
        self._state = "idle"
        self._error_msg = ""
      return RedPandaMonitorSnapshot(self._state, self._pending_serials, self._error_msg)

  def _poll_loop(self) -> None:
    try:
      from openpilot.common.realtime import drop_realtime
      drop_realtime()
    except ImportError:
      pass
    while True:
      try:
        self.poll_once()
      except Exception:
        self._log_exception("SubaruRedPandaMonitor poll error")
      time.sleep(self._poll_interval)

  def start_flash(self, *, synchronous: bool = False) -> bool:
    with self._lock:
      if self._state == "flashing" or not self._pending_serials:
        return False
      targets = list(self._pending_serials)
      self._state = "flashing"
      self._error_msg = ""

    if synchronous:
      self._flash_worker(targets)
    else:
      threading.Thread(target=self._flash_worker, args=(targets,), name="subaru_red_panda_flash", daemon=True).start()
    return True

  def _flash_worker(self, targets: list[str]) -> None:
    err_msg = ""
    try:
      flash_subaru_long(
        targets,
        fw_path=self._fw_path,
        panda_cls=self._get_panda_cls(),
        panda_dfu_cls=self._get_panda_dfu_cls(),
        log_info=self._log_info,
        log_error=self._log_error,
        log_exception=self._log_exception,
        raise_on_error=True,
      )
    except Exception as e:
      err_msg = str(e)

    # one repaired from DFU mode comes back under another serial, which the next poll finds
    targets = [s for s in targets if not s.startswith(DFU_PREFIX)]
    expected_sig = self._get_expected_sig()
    rechecked: dict[str, str] = {}
    if expected_sig is not None:
      for serial in targets:
        res = self._probe_serial(serial, expected_sig)
        if res is not None:
          rechecked[serial] = res

    if not err_msg and all(rechecked.get(s) == "up_to_date" for s in targets):
      self._mark_up_to_date_recorded()

    with self._lock:
      for serial in targets:
        self._checked.pop(serial, None)
      self._checked.update(rechecked)
      pending = tuple(sorted(s for s in targets if self._checked.get(s) != "up_to_date"))
      self._pending_serials = pending
      if err_msg or pending:
        self._state = "error"
        self._error_msg = err_msg or "Signature verification failed after flash"
      else:
        self._state = "idle"
        self._error_msg = ""


_red_panda_monitor: SubaruRedPandaMonitor | None = None
_red_panda_monitor_lock = threading.Lock()


def get_red_panda_monitor() -> SubaruRedPandaMonitor:
  global _red_panda_monitor
  with _red_panda_monitor_lock:
    if _red_panda_monitor is None:
      _red_panda_monitor = SubaruRedPandaMonitor()
    _red_panda_monitor.start()
    return _red_panda_monitor


if __name__ == "__main__":
  from panda import Panda
  flash_subaru_long(Panda.usb_list())
