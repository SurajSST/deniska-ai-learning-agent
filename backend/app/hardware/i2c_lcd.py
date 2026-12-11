"""Optional RPLCD adapter for 20x4 I2C character displays.

This driver is deliberately lazy: importing the backend does not require RPLCD
or access to an I2C bus. Verify voltage, backpack chipset and address before use.
"""

from __future__ import annotations

from typing import Any


class I2CDisplayConfigurationError(ValueError):
    pass


class RPLCDDisplay:
    def __init__(
        self, *, address: int, bus: int = 1, columns: int = 20, rows: int = 4,
        expander: str, lcd: Any | None = None,
    ) -> None:
        if not 0x03 <= address <= 0x77:
            raise I2CDisplayConfigurationError("I2C address must be a 7-bit device address")
        if bus < 0 or columns < 1 or rows < 1:
            raise I2CDisplayConfigurationError("bus, columns and rows must be positive")
        self.address = address
        self.columns = columns
        self.rows = rows
        if lcd is None:
            try:
                from RPLCD.i2c import CharLCD
            except ImportError as exc:
                raise RuntimeError("Install the optional RPLCD package on Raspberry Pi OS") from exc
            lcd = CharLCD(
                expander, address=address, port=bus, cols=columns, rows=rows,
                auto_linebreaks=False,
            )
        self._lcd = lcd

    def write_line(self, row: int, text: str) -> None:
        if not 0 <= row < self.rows:
            raise IndexError("display row is out of range")
        self._lcd.cursor_pos = (row, 0)
        self._lcd.write_string(str(text)[: self.columns].ljust(self.columns))

    def clear(self) -> None:
        self._lcd.clear()

    def close(self) -> None:
        close = getattr(self._lcd, "close", None)
        if callable(close):
            close()


def create_two_lcd_displays(
    *, question_address: int, options_address: int, bus: int = 1,
    expander: str,
) -> tuple[RPLCDDisplay, RPLCDDisplay]:
    if question_address == options_address:
        raise I2CDisplayConfigurationError(
            "Both LCDs have the same I2C address; change a backpack address jumper or use an I2C multiplexer"
        )
    return (
        RPLCDDisplay(address=question_address, bus=bus, expander=expander),
        RPLCDDisplay(address=options_address, bus=bus, expander=expander),
    )
