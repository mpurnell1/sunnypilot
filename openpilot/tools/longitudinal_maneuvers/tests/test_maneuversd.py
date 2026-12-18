from openpilot.common.constants import CV
from openpilot.common.realtime import DT_MDL
from openpilot.tools.longitudinal_maneuvers.maneuversd import MANEUVERS, Action, Maneuver


def test_top_speed_is_the_fastest_the_maneuver_drives():
  top = {m.description: round(m.top_speed * CV.MS_TO_KPH) for m in MANEUVERS}
  assert top["come to stop"] == 18
  assert top["start from stop"] == 33
  assert top["gas step response: +2m/s^2 from 20mph"] == 54
  assert top["brake step response: -3.5m/s^2 from 20mph"] == 32


def test_a_maneuver_waits_while_the_set_speed_is_low():
  maneuver = Maneuver("gas", [Action([1], [3])], initial_speed=5.)
  for _ in range(int(10 / DT_MDL)):
    maneuver.get_accel(5., True, False, False, True)
  assert not maneuver.active
  for _ in range(int(4 / DT_MDL)):
    maneuver.get_accel(5., True, False, False, False)
  assert maneuver.active
