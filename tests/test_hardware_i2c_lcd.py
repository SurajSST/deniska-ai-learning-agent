import pytest

from backend.app.hardware.i2c_lcd import (
    I2CDisplayConfigurationError,
    RPLCDDisplay,
    create_two_lcd_displays,
)


class FakeLCD:
    def __init__(self):
        self.cursor_pos = None
        self.writes = []
        self.cleared = False

    def write_string(self, text):
        self.writes.append(text)

    def clear(self):
        self.cleared = True


def test_rplcd_adapter_writes_padded_twenty_character_rows():
    fake = FakeLCD()
    display = RPLCDDisplay(address=0x27, expander="PCF8574", lcd=fake)
    display.write_line(2, "Hello")
    assert fake.cursor_pos == (2, 0)
    assert fake.writes == ["Hello" + " " * 15]


def test_rplcd_adapter_rejects_invalid_address():
    with pytest.raises(I2CDisplayConfigurationError):
        RPLCDDisplay(address=0x180, expander="PCF8574", lcd=FakeLCD())


def test_two_lcd_factory_rejects_address_collision():
    with pytest.raises(I2CDisplayConfigurationError, match="same I2C address"):
        create_two_lcd_displays(question_address=0x27, options_address=0x27, expander="PCF8574")
