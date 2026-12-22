from opendbc.car.can_definitions import CanData
from openpilot.selfdrive.car.subaru_module_read import BUSES, DIDS, FUNCTIONAL_ADDR, read_modules

ENGINE_RX = 0x7E8
PART_NUMBER = 0xF187


class FakeCar:
  def __init__(self):
    self.sent = []
    self.pending = []

  def can_send(self, msgs):
    self.sent += msgs
    for msg in msgs:
      if (msg.address, msg.src, msg.dat[:4]) == (FUNCTIONAL_ADDR, 0, b"\x03\x22" + PART_NUMBER.to_bytes(2, 'big')):
        self.pending.append(CanData(ENGINE_RX, b"\x07\x62" + PART_NUMBER.to_bytes(2, 'big') + b"AS69", 0))

  def can_recv(self, wait_for_one=False):
    msgs, self.pending = self.pending, []
    return [msgs]


class TestSubaruModuleRead:
  def test_read_modules(self):
    fake = FakeCar()
    modules = read_modules(fake.can_recv, fake.can_send, timeout=0.01)
    assert modules == [{"bus": 0, "addr": "0x7e0", "did": "0xf187", "data": b"AS69".hex()}]

  def test_functional_requests(self):
    fake = FakeCar()
    read_modules(fake.can_recv, fake.can_send, timeout=0.01)
    assert [(msg.address, msg.src, msg.dat[1]) for msg in fake.sent] == [(FUNCTIONAL_ADDR, bus, 0x22) for bus in BUSES for _ in DIDS]
