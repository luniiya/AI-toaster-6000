"""MAX31855 K-type thermocouple converter over SPI (read-only, 32-bit frame).

Frame layout (datasheet, MSB first):
  D31..D18  thermocouple temperature, 14-bit two's complement, 0.25 C/LSB
  D16       fault flag (any of D2..D0)
  D15..D4   cold-junction (chip) temperature, 12-bit two's complement, 0.0625 C/LSB
  D2 SCV    thermocouple shorted to VCC
  D1 SCG    thermocouple shorted to GND  (also what a *grounded* probe looks like:
            the MAX31855 needs an ungrounded / insulated junction)
  D0 OC     open circuit (probe unplugged or broken)
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Reading:
    tc_c: float | None
    cj_c: float
    fault: str | None


def _signed(value: int, bits: int) -> int:
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def decode(frame: bytes) -> Reading:
    if len(frame) != 4:
        raise ValueError("MAX31855 frame must be 4 bytes")
    raw = int.from_bytes(frame, "big")
    cj = _signed((raw >> 4) & 0xFFF, 12) * 0.0625
    if raw & 0x10000:
        if raw & 0x1:
            f = "open"
        elif raw & 0x2:
            f = "short_gnd"
        elif raw & 0x4:
            f = "short_vcc"
        else:
            f = "unknown"
        return Reading(None, cj, f)
    tc = _signed((raw >> 18) & 0x3FFF, 14) * 0.25
    return Reading(tc, cj, None)


class MAX31855:
    """Thin spidev wrapper. bus 0 / CE0 => /dev/spidev0.0 (dtparam=spi=on)."""

    def __init__(self, bus: int = 0, device: int = 0, hz: int = 1_000_000):
        import spidev  # imported lazily so tests run anywhere
        self.spi = spidev.SpiDev()
        self.spi.open(bus, device)
        self.spi.max_speed_hz = hz      # chip max is 5 MHz
        self.spi.mode = 0

    def read(self) -> Reading:
        return decode(bytes(self.spi.readbytes(4)))

    def close(self) -> None:
        self.spi.close()
