from opendbc.car import uds
from opendbc.car.can_definitions import CanRecvCallable, CanSendCallable
from opendbc.car.isotp_parallel_query import IsoTpParallelQuery

from openpilot.common.swaglog import cloudlog

FUNCTIONAL_ADDR = 0x7DF
ADDRS = [addr for addr in range(0x700, 0x7F8) if addr not in uds.FUNCTIONAL_ADDRS]
BUSES = (0, 1)

# identification only: no VIN, no serial number
DIDS = (
  0xF100,  # Subaru application data
  0xF182,  # Subaru calibration
  uds.DATA_IDENTIFIER_TYPE.VEHICLE_MANUFACTURER_SPARE_PART_NUMBER,
  uds.DATA_IDENTIFIER_TYPE.VEHICLE_MANUFACTURER_ECU_SOFTWARE_NUMBER,
  uds.DATA_IDENTIFIER_TYPE.VEHICLE_MANUFACTURER_ECU_SOFTWARE_VERSION_NUMBER,
  uds.DATA_IDENTIFIER_TYPE.SYSTEM_SUPPLIER_IDENTIFIER,
  uds.DATA_IDENTIFIER_TYPE.VEHICLE_MANUFACTURER_ECU_HARDWARE_NUMBER,
  uds.DATA_IDENTIFIER_TYPE.SYSTEM_SUPPLIER_ECU_HARDWARE_VERSION_NUMBER,
  uds.DATA_IDENTIFIER_TYPE.SYSTEM_SUPPLIER_ECU_SOFTWARE_VERSION_NUMBER,
)


def read_modules(can_recv: CanRecvCallable, can_send: CanSendCallable, timeout: float = 0.1) -> list[dict]:
  modules = []
  for bus in BUSES:
    for did in DIDS:
      request = bytes([uds.SERVICE_TYPE.READ_DATA_BY_IDENTIFIER]) + did.to_bytes(2, 'big')
      response = bytes([uds.SERVICE_TYPE.READ_DATA_BY_IDENTIFIER + 0x40]) + did.to_bytes(2, 'big')
      query = IsoTpParallelQuery(can_send, can_recv, bus, ADDRS, [request], [response], functional_addrs=[FUNCTIONAL_ADDR])
      for (addr, _), data in query.get_data(timeout).items():
        modules.append({"bus": bus, "addr": hex(addr), "did": hex(did), "data": data.hex()})

  cloudlog.event("subaru module read", modules=modules)
  return modules
