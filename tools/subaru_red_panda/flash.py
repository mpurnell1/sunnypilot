# /// script
# requires-python = ">=3.9"
# dependencies = ["libusb1", "libusb-package"]
# ///
"""Flash a Red Panda with the Subaru gen2 firmware from a computer. See docs/SUBARU_GEN2_INSTALL.md."""
import ctypes
import hashlib
import struct
import sys
import time
import traceback
import urllib.request

import libusb_package
import usb1

usb1._libusb1.loadLibrary(ctypes.CDLL(str(libusb_package.get_library_path())))

REPO = "https://raw.githubusercontent.com/mpurnell1/sunnypilot/subaru-gen2-long"
FIRMWARE_URL = f"{REPO}/openpilot/sunnypilot/selfdrive/pandad/subaru_long_fw.bin.signed"
BOOTLOADER_URL = f"{REPO}/tools/subaru_red_panda/bootloader.bin"
BOOTLOADER_SHA256 = "4dcb6e624e9592bf1383cad6432a2ac40a777b107008c3e13bb1c8209daa8845"

PANDA_VIDS, PANDA_APP, PANDA_BOOT = (0xBBAA, 0x3801), 0xDDCC, 0xDDEE
DFU_ID = (0x0483, 0xDF11)
RED_PANDA = 7
IN = usb1.ENDPOINT_IN | usb1.TYPE_VENDOR | usb1.RECIPIENT_DEVICE
TIMEOUT = 15000  # ms
WAIT = 20  # s
SECTOR = 0x20000
BOOTLOADER_ADDRESS, FIRMWARE_ADDRESS = 0x8000000, 0x8020000
FLASH_FILL = b"\xff\xde"
DFU_DNLOAD, DFU_GETSTATUS, DFU_CLRSTATUS, DFU_ABORT = 1, 3, 4, 6
DFU_BLOCK = 0x400

NOT_FOUND = "No panda found. Check that the cable is in the panda's USB-A port and in the computer, then run this again."
NEEDS_DRIVER = "Windows needs a driver to continue. Leave the panda plugged in, follow the driver steps in the install guide, then run this again."
NO_DFU = NEEDS_DRIVER if sys.platform == "win32" else "The panda did not show up in DFU mode. Leave it plugged in and run this again."


CANNOT_OPEN = NEEDS_DRIVER if sys.platform == "win32" else "The panda is there but cannot be opened. On Linux, run this with sudo."


class FlashError(Exception):
  pass


def scan(context):
  """[(state, device)] of every panda on USB; the state is 'app', 'boot' or 'dfu'."""
  found = []
  for d in context.getDeviceList(skip_on_error=True):
    vid, pid = d.getVendorID(), d.getProductID()
    if (vid, pid) == DFU_ID:
      found.append(("dfu", d))
    elif vid in PANDA_VIDS and pid in (PANDA_APP, PANDA_BOOT):
      found.append(("app" if pid == PANDA_APP else "boot", d))
  return found


class Usb:
  """The one panda on USB, opened. Waits for it to come back after a reset."""

  def __init__(self, want=("app", "boot", "dfu"), wait=0):
    deadline = time.monotonic() + wait
    while not self._open(want, last=time.monotonic() >= deadline):
      time.sleep(0.2)

  def _open(self, want, last):
    self.state = "none"
    self.context = usb1.USBContext()
    self.context.open()
    try:
      found = scan(self.context)
      if len(found) > 1:
        raise FlashError("More than one panda is plugged in. Unplug the others and run this again.")
      if found and found[0][0] in want:
        self.state = found[0][0]
        self.handle = found[0][1].open()
        if self.state != "dfu":
          self.handle.claimInterface(0)  # Windows refuses bulk writes on an unclaimed interface
        return True
      if last:
        raise FlashError(NO_DFU if want == ("dfu",) else NOT_FOUND)
    except usb1.USBError as e:
      if last:
        self.context.close()
        raise FlashError(f"{CANNOT_OPEN} ({self.state}, {type(e).__name__})") from e
    except FlashError:
      self.context.close()
      raise
    self.context.close()
    return False

  def __enter__(self):
    return self

  def __exit__(self, *_):
    self.handle.close()
    self.context.close()

  def read(self, request, length=0x40):
    return bytes(self.handle.controlRead(IN, request, 0, 0, length, TIMEOUT))

  def command(self, request, value=0):
    self.handle.controlWrite(IN, request, value, 0, b"", TIMEOUT)

  def reset(self, request, value=0):
    try:
      self.command(request, value)
    except usb1.USBError:
      pass  # it resets before it answers
    time.sleep(2)


def check_red_panda(panda):
  hw_type = panda.read(0xC1)
  if hw_type != bytes([RED_PANDA]):
    raise FlashError(f"This is not a Red Panda (hardware type {hw_type.hex()}). Nothing was changed.")


def up_to_date(panda, firmware):
  return panda.state == "app" and panda.read(0xD3) + panda.read(0xD4) == firmware[-128:]


def enter_bootloader():
  with Usb(("app", "boot"), WAIT) as panda:
    if panda.state == "app":
      panda.reset(0xD1, 1)


def write_firmware(firmware):
  enter_bootloader()
  with Usb(("boot",), WAIT) as panda:
    check_red_panda(panda)
    if panda.read(0xB0, 0xC)[4:8] != b"\xde\xad\xd0\x0d":
      raise FlashError("The panda's bootloader did not answer. Run this again.")
    print("Writing the firmware...")
    sectors = len(firmware) // SECTOR + 1
    code = firmware + (FLASH_FILL * (sectors * SECTOR // 2))[len(firmware):]
    panda.command(0xB1)
    for i in range(1, sectors + 1):
      panda.command(0xB2, i)
    for i in range(0, len(code), 0x200):
      panda.handle.bulkWrite(2, code[i:i + 0x200], TIMEOUT)
    panda.reset(0xD8)


def dfu_send(handle, block, data):
  handle.controlWrite(0x21, DFU_DNLOAD, block, 0, data, TIMEOUT)
  deadline = time.monotonic() + 30
  while True:
    status = bytes(handle.controlRead(0x21, DFU_GETSTATUS, 0, 0, 6, TIMEOUT))
    if status[0] != 0:
      raise FlashError(f"The bootloader write failed (status {status.hex()}). Leave the panda plugged in and run this again.")
    if status[1] == 0:
      return
    if time.monotonic() > deadline:
      raise FlashError("The bootloader write timed out. Leave the panda plugged in and run this again.")


def flash_layout(handle):
  for lang in (0, 0x0409):
    for i in range(1, 20):
      try:
        s = handle.getStringDescriptor(i, lang)
      except (ValueError, usb1.USBError):
        continue  # the ROM answers some indexes with a malformed string
      if s and s.startswith("@Internal Flash"):
        return s
  return ""


def write_bootloader(bootloader):
  with Usb(("dfu",), WAIT) as dfu:
    h = dfu.handle
    layout = flash_layout(h)
    if not layout or sum(int(s.split("*")[0]) for s in layout.split("/")[-1].split(",")) != 8:
      raise FlashError(f"The device in DFU mode is not a Red Panda ({layout!r}). Nothing was changed on it.")

    print("Writing the bootloader...")
    state = h.controlRead(0x21, DFU_GETSTATUS, 0, 0, 6, TIMEOUT)[4]
    if state == 0xA:
      h.controlRead(0x21, DFU_CLRSTATUS, 0, 0, 0, TIMEOUT)
    elif state == 0x9:
      h.controlWrite(0x21, DFU_ABORT, 0, 0, b"", TIMEOUT)
    h.controlRead(0x21, DFU_GETSTATUS, 0, 0, 6, TIMEOUT)

    for address in (BOOTLOADER_ADDRESS, FIRMWARE_ADDRESS):
      dfu_send(h, 0, b"\x41" + struct.pack("<I", address))
    dfu_send(h, 0, b"\x21" + struct.pack("<I", BOOTLOADER_ADDRESS))
    code = bootloader + b"\xff" * (-len(bootloader) % DFU_BLOCK)
    for i in range(len(code) // DFU_BLOCK):
      dfu_send(h, 2 + i, code[i * DFU_BLOCK:(i + 1) * DFU_BLOCK])

    dfu_send(h, 0, b"\x21" + struct.pack("<I", BOOTLOADER_ADDRESS))
    try:
      h.controlWrite(0x21, DFU_DNLOAD, 2, 0, b"", TIMEOUT)
      h.controlRead(0x21, DFU_GETSTATUS, 0, 0, 6, TIMEOUT)
    except usb1.USBError:
      pass  # it starts the bootloader before it answers
    time.sleep(2)


def download(url):
  try:
    with urllib.request.urlopen(url, timeout=30) as r:
      return r.read()
  except OSError as e:
    raise FlashError(f"Could not download the firmware ({e}). Check your internet connection. Nothing was changed.") from e


def load():
  bootloader, firmware = download(BOOTLOADER_URL), download(FIRMWARE_URL)
  length = struct.unpack("<I", firmware[:4])[0]
  if hashlib.sha256(bootloader).hexdigest() != BOOTLOADER_SHA256 or len(firmware) != length + 128 or b"SUBARU-STEERING" not in firmware:
    raise FlashError("The download is damaged. Run this again. Nothing was changed.")
  return bootloader, firmware


def flash():
  bootloader, firmware = load()

  with Usb() as panda:
    in_dfu = panda.state == "dfu"
    if not in_dfu:
      check_red_panda(panda)
      if up_to_date(panda, firmware):
        return "Already flashed, nothing to do."
  print("Found the panda. Do not unplug it until this says Done.")

  if not in_dfu:
    write_firmware(firmware)
    with Usb(("app", "boot"), WAIT) as panda:
      if up_to_date(panda, firmware):
        return "Done. The Red Panda is flashed."
    # a factory Red Panda's bootloader refuses this firmware's signature
    print("Replacing the factory bootloader.")
    enter_bootloader()
    with Usb(("boot",), WAIT) as panda:
      panda.reset(0xD1, 0)

  write_bootloader(bootloader)
  write_firmware(firmware)
  with Usb(("app", "boot"), WAIT) as panda:
    if not up_to_date(panda, firmware):
      raise FlashError("The firmware did not start. Leave the panda plugged in and run this again.")
  return "Done. The Red Panda is flashed."


def main():
  try:
    print(flash())
    return 0
  except FlashError as e:
    print(f"\n{e}")
  except usb1.USBError:
    traceback.print_exc()
    print("\nUSB error. Leave the panda plugged in and run this again.")
  return 1


if __name__ == "__main__":
  sys.exit(main())
