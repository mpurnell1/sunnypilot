from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.controls.lib.longitudinal_planner import (
  A_CRUISE_DECEL_TAU,
  A_CRUISE_DECEL_TAU_CARS,
  A_CRUISE_MIN,
  A_FORCE_DECEL_MIN,
  get_cruise_accel,
)


class TestSubaruCruiseDecelTau(OpenpilotTestCase):
  def test_forester_only_gate(self):
    assert A_CRUISE_DECEL_TAU_CARS == ("SUBARU_FORESTER",)

  def test_default_keeps_stock_cruise_decel(self):
    # v_error = -1.0 m/s -> clipped to A_CRUISE_MIN (-0.5), uncapped by decel_tau
    a_default = get_cruise_accel(19.0, 20.0, -0.5, -0.5, 0.05)
    assert abs(a_default - A_CRUISE_MIN) < 1e-9

  def test_decel_tau_eases_cruise_reduction_only(self):
    # v_error = -1.0 m/s / 3.5 -> -0.2857 m/s^2
    a_eased = get_cruise_accel(19.0, 20.0, -0.5, -0.5, 0.05, decel_tau=A_CRUISE_DECEL_TAU)
    assert abs(a_eased - (-1.0 / A_CRUISE_DECEL_TAU)) < 1e-6
    # forced decel keeps its own path
    a_forced = get_cruise_accel(0.0, 20.0, -1.2, -1.2, 0.05, a_min=A_FORCE_DECEL_MIN, decel_tau=A_CRUISE_DECEL_TAU)
    assert abs(a_forced - A_FORCE_DECEL_MIN) < 1e-9
