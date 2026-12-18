from openpilot.common.constants import CV
from openpilot.tools.longitudinal_maneuvers.maneuversd import MANEUVERS


def test_top_speed_is_the_fastest_the_maneuver_drives():
  top = {m.description: round(m.top_speed * CV.MS_TO_KPH) for m in MANEUVERS}
  assert top["come to stop"] == 18
  assert top["start from stop"] == 33
  assert top["gas step response: +2m/s^2 from 20mph"] == 54
  assert top["brake step response: -3.5m/s^2 from 20mph"] == 32
