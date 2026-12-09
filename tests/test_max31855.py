"""Frames built from the MAX31855 datasheet's example table."""
import pytest

from toaster400.max31855 import decode


def frame(tc_14bit: int, cj_12bit: int, fault_bits: int = 0) -> bytes:
    raw = ((tc_14bit & 0x3FFF) << 18) | ((cj_12bit & 0xFFF) << 4) | (fault_bits & 0x7)
    if fault_bits:
        raw |= 1 << 16
    return raw.to_bytes(4, "big")


@pytest.mark.parametrize("bits,expect", [
    (0b01100100000000, 1600.00),
    (0b00111110100000, 1000.00),
    (0b00000110010011, 100.75),
    (0b00000001100100, 25.00),
    (0b00000000000000, 0.00),
    (0b11111111111111, -0.25),
    (0b11110000011000, -250.00),
])
def test_thermocouple_values(bits, expect):
    r = decode(frame(bits, 0b000110010000))
    assert r.fault is None
    assert r.tc_c == pytest.approx(expect)
    assert r.cj_c == pytest.approx(25.0)


@pytest.mark.parametrize("bits,expect", [(0b011111110000, 127.0), (0b011001001001, 100.5625),
                                         (0b111111111111, -0.0625), (0b110010010000, -55.0)])
def test_cold_junction(bits, expect):
    assert decode(frame(0, bits)).cj_c == pytest.approx(expect)


@pytest.mark.parametrize("fb,name", [(0b001, "open"), (0b010, "short_gnd"), (0b100, "short_vcc")])
def test_faults_give_no_temperature(fb, name):
    r = decode(frame(0b00000110010011, 0, fb))
    assert r.fault == name and r.tc_c is None


def test_wrong_length():
    with pytest.raises(ValueError):
        decode(b"\x00\x00")
