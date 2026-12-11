import pytest

from backend.app.hardware.joystick import JoystickCalibration, JoystickNavigator


def test_joystick_deadzone_returns_neutral():
    nav = JoystickNavigator(JoystickCalibration(center_x=512, center_y=512, deadzone=0.18))
    assert nav.direction(520, 500) == "neutral"


def test_joystick_maps_cardinal_directions():
    nav = JoystickNavigator(JoystickCalibration(center_x=512, center_y=512, deadzone=0.15))
    assert nav.direction(950, 512) == "right"
    assert nav.direction(70, 512) == "left"
    assert nav.direction(512, 70) == "down"
    assert nav.direction(512, 950) == "up"


def test_selection_wraps_in_both_directions():
    assert JoystickNavigator.move_selection(0, 4, "up") == 3
    assert JoystickNavigator.move_selection(3, 4, "down") == 0
    assert JoystickNavigator.move_selection(1, 4, "neutral") == 1


def test_invalid_adc_sample_is_rejected():
    nav = JoystickNavigator()
    with pytest.raises(ValueError):
        nav.direction(1200, 512)
