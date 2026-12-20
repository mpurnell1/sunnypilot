"""
Copyright (c) 2021-, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
"""
from types import SimpleNamespace

from openpilot.common.params import Params
from openpilot.common.realtime import DT_MDL
from openpilot.common.test import OpenpilotTestCase
from openpilot.sunnypilot.selfdrive.controls.lib.e2e_alerts_helper import (
  E2EAlertsHelper,
  GREEN_LIGHT_ARM_X_THRESHOLD,
  GREEN_LIGHT_X_THRESHOLD,
)
from openpilot.sunnypilot.selfdrive.selfdrived.events import EventsSP


def make_sm(v_ego=0.0, path_end=5.0, lead_d=None, gas=False, enabled=False):
  cs = SimpleNamespace(standstill=v_ego < 0.1, vEgo=v_ego, gasPressed=gas)
  lead = SimpleNamespace(present=lead_d is not None, dRel=lead_d if lead_d is not None else 0.0)
  return {
    'carState': cs,
    'carControl': SimpleNamespace(enabled=enabled),
    'modelV2': SimpleNamespace(position=SimpleNamespace(x=[0.0, path_end])),
    'radarState': SimpleNamespace(leadOne=lead),
  }


class TestE2EAlertsHelper(OpenpilotTestCase):
  def setUp(self):
    super().setUp()
    params = Params()
    params.put_bool("GreenLightAlert", True)
    params.put_bool("LeadDepartAlert", True)
    self.helper = E2EAlertsHelper()

  def step(self, seconds, **kw):
    events, count = EventsSP(), 0
    for _ in range(round(seconds / DT_MDL)):
      self.helper.update(make_sm(**kw), events)
      count += len(events.names)
      events.clear()
    return count

  def come_to_stop(self, path_end=5.0, lead_d=None):
    assert self.step(0.5, v_ego=10.0, path_end=40.0) == 0
    assert self.step(2.1, v_ego=0.0, path_end=path_end, lead_d=lead_d) == 0

  def test_green_light_transition(self):
    self.come_to_stop(path_end=GREEN_LIGHT_ARM_X_THRESHOLD - 5.0)
    assert self.step(0.5, path_end=GREEN_LIGHT_X_THRESHOLD + 5.0) == 1

  def test_green_light_open_path_no_arm(self):
    self.come_to_stop(path_end=GREEN_LIGHT_X_THRESHOLD + 5.0)
    assert self.step(1.0, path_end=GREEN_LIGHT_X_THRESHOLD + 5.0) == 0

  def test_green_light_cross_traffic_no_rearm(self):
    self.come_to_stop(path_end=GREEN_LIGHT_ARM_X_THRESHOLD - 5.0)
    # cross-traffic drags path past 30 m then clears
    assert self.step(1.0, path_end=GREEN_LIGHT_X_THRESHOLD + 3.0, lead_d=30.0) == 0
    assert self.step(1.0, path_end=GREEN_LIGHT_X_THRESHOLD + 3.0, lead_d=None) == 0

  def test_green_light_lead_flicker_single_chime(self):
    self.come_to_stop(path_end=GREEN_LIGHT_ARM_X_THRESHOLD - 5.0)
    assert self.step(0.5, path_end=GREEN_LIGHT_X_THRESHOLD + 5.0) == 1
    for _ in range(3):
      assert self.step(0.3, path_end=GREEN_LIGHT_ARM_X_THRESHOLD - 5.0, lead_d=30.0) == 0
      assert self.step(0.3, path_end=GREEN_LIGHT_ARM_X_THRESHOLD - 5.0, lead_d=None) == 0
      assert self.step(0.5, path_end=GREEN_LIGHT_X_THRESHOLD + 5.0, lead_d=None) == 0

  def test_green_light_rearms_after_moving(self):
    self.come_to_stop(path_end=GREEN_LIGHT_ARM_X_THRESHOLD - 5.0)
    assert self.step(0.5, path_end=GREEN_LIGHT_X_THRESHOLD + 5.0) == 1
    self.come_to_stop(path_end=GREEN_LIGHT_ARM_X_THRESHOLD - 5.0)
    assert self.step(0.5, path_end=GREEN_LIGHT_X_THRESHOLD + 5.0) == 1

  def test_lead_depart_transition(self):
    self.come_to_stop(path_end=5.0, lead_d=5.0)
    assert self.step(1.1, path_end=5.0, lead_d=5.0) == 0
    assert self.step(0.5, path_end=5.0, lead_d=7.0) == 1
    assert self.step(0.5, path_end=5.0, lead_d=7.5) == 0
