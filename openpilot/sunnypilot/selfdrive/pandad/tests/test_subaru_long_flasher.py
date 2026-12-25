import pytest

from panda import Panda
from openpilot.sunnypilot.selfdrive.pandad import subaru_long_flasher
from openpilot.sunnypilot.selfdrive.pandad.subaru_long_flasher import FW_PATH, flash_subaru_long, get_fw_build

IMAGE_SIG = Panda.get_signature_from_firmware(FW_PATH)
OTHER_SIG = bytes(len(IMAGE_SIG))


class FakePanda:
  def __init__(self, hw_type=Panda.HW_TYPE_RED_PANDA, release_bootloader=False):
    self.hw_type = hw_type
    self.release_bootloader = release_bootloader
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
    return [self.panda.get_usb_serial()]

  def __call__(self, serial):
    return self.panda


@pytest.fixture
def subaru(mocker):
  mocker.patch.object(subaru_long_flasher, "_is_subaru", return_value=True)


class TestSubaruLongFlasher:
  def connect(self, mocker, **kwargs):
    panda = FakePanda(**kwargs)
    mocker.patch.object(subaru_long_flasher, "Panda", FakeUsb(panda))
    self.alert = mocker.patch.object(subaru_long_flasher, "set_offroad_alert")
    return panda

  def test_fw_build(self):
    assert 0 < get_fw_build() <= 0xFFFF

  @pytest.mark.usefixtures("subaru")
  @pytest.mark.parametrize("release_bootloader", [False, True])
  def test_flash(self, mocker, release_bootloader):
    panda = self.connect(mocker, release_bootloader=release_bootloader)
    flash_subaru_long()
    assert (panda.bootstub, panda.signature) == (False, IMAGE_SIG)
    self.alert.assert_called_once_with("Offroad_SubaruRedPandaUpToDate", True)

  @pytest.mark.usefixtures("subaru")
  def test_flash_failed(self, mocker):
    panda = self.connect(mocker, release_bootloader=True)
    panda.recovers = False
    flash_subaru_long()
    self.alert.assert_called_once_with("Offroad_SubaruRedPandaUpdateFailed", True, "bootloader not replaced")

  @pytest.mark.usefixtures("subaru")
  def test_other_panda(self, mocker):
    panda = self.connect(mocker, hw_type=Panda.HW_TYPE_BODY)
    flash_subaru_long()
    assert panda.signature == OTHER_SIG

  def test_other_brand(self, mocker):
    panda = self.connect(mocker)
    flash_subaru_long()
    assert panda.signature == OTHER_SIG
