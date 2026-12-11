import pytest

from backend.app.hardware.mcp3008 import MCP3008Reader


class FakeSPI:
    def __init__(self, response):
        self.response = response
        self.sent = None

    def xfer2(self, data):
        self.sent = data
        return self.response


def test_mcp3008_reads_ten_bit_channel_value():
    spi = FakeSPI([0, 0b00000010, 0b10101010])
    adc = MCP3008Reader(spi=spi)
    assert adc.read_channel(3) == 0b1010101010
    assert spi.sent == [1, (8 + 3) << 4, 0]


def test_mcp3008_rejects_invalid_channel():
    adc = MCP3008Reader(spi=FakeSPI([0, 0, 0]))
    with pytest.raises(ValueError):
        adc.read_channel(8)
