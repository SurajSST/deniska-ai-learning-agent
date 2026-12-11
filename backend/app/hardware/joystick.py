"""Hardware-independent KY-023 joystick navigation logic."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Direction = Literal["up", "down", "left", "right", "neutral"]


@dataclass(frozen=True)
class JoystickCalibration:
    center_x: int = 512
    center_y: int = 512
    max_value: int = 1023
    deadzone: float = 0.18
    invert_y: bool = True

    def __post_init__(self) -> None:
        if self.max_value <= 0:
            raise ValueError("max_value must be positive")
        if not 0 <= self.deadzone < 1:
            raise ValueError("deadzone must be between 0 and 1")
        if not 0 <= self.center_x <= self.max_value or not 0 <= self.center_y <= self.max_value:
            raise ValueError("calibration centre must be inside the ADC range")


class JoystickNavigator:
    """Convert ADC samples into stable cardinal navigation events."""

    def __init__(self, calibration: JoystickCalibration | None = None) -> None:
        self.calibration = calibration or JoystickCalibration()

    def direction(self, x: int, y: int) -> Direction:
        c = self.calibration
        if not 0 <= x <= c.max_value or not 0 <= y <= c.max_value:
            raise ValueError("joystick sample is outside the configured ADC range")
        scale = float(c.max_value)
        dx = (x - c.center_x) / scale
        dy = (y - c.center_y) / scale
        if c.invert_y:
            dy = -dy
        if abs(dx) <= c.deadzone and abs(dy) <= c.deadzone:
            return "neutral"
        if abs(dx) > abs(dy):
            return "right" if dx > 0 else "left"
        return "down" if dy > 0 else "up"

    @staticmethod
    def move_selection(current: int, option_count: int, direction: Direction) -> int:
        if option_count < 1:
            raise ValueError("option_count must be positive")
        if not 0 <= current < option_count:
            raise ValueError("current selection is out of range")
        if direction in ("up", "left"):
            return (current - 1) % option_count
        if direction in ("down", "right"):
            return (current + 1) % option_count
        return current
