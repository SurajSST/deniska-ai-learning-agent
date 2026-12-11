"""Optional SPI ADC adapter for MCP3008 analogue inputs."""

from __future__ import annotations

from typing import Any


class MCP3008Reader:
    """Read MCP3008 channels 0-7; keep the SPI dependency lazy and injectable."""

    def __init__(
        self, *, bus: int = 0, device: int = 0, max_speed_hz: int = 1_350_000,
        spi: Any | None = None,
    ) -> None:
        if bus < 0 or device < 0 or max_speed_hz <= 0:
            raise ValueError("SPI bus, device and speed must be valid positive values")
        if spi is None:
            try:
                import spidev
            except ImportError as exc:
                raise RuntimeError("Install python3-spidev on Raspberry Pi OS to use the MCP3008") from exc
            spi = spidev.SpiDev()
            spi.open(bus, device)
            spi.max_speed_hz = max_speed_hz
            spi.mode = 0
        self._spi = spi

    def read_channel(self, channel: int) -> int:
        if not 0 <= channel <= 7:
            raise ValueError("MCP3008 channel must be between 0 and 7")
        response = self._spi.xfer2([1, (8 + channel) << 4, 0])
        return ((response[1] & 0x03) << 8) | response[2]

    def close(self) -> None:
        close = getattr(self._spi, "close", None)
        if callable(close):
            close()
