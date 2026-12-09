"""Shelly Gen2+/Gen3 smart plug client with a dead-man heartbeat.

Every ON command carries `toggle_after=deadman_s`: the timer runs *on the plug*,
so if this process, the Pi, or the Wi-Fi dies, the plug switches the oven off
by itself within deadman_s seconds. While toasting we re-send ON every
`heartbeat_s` (< deadman_s), which re-arms the timer without clicking the relay
(the output is already on). Verify that on your unit: assembly step 6, test T6.

Relay budget: the Plug S Gen3 is rated for 10 000 switching cycles. This design
switches it twice per toast (on, off) and never uses it for temperature
regulation; the oven's own thermostat does that. See report, "Relay life".
"""
from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class PlugStatus:
    on: bool
    power_w: float
    voltage_v: float
    temp_c: float | None


class ShellyPlug:
    def __init__(self, host: str, password: str | None = None, deadman_s: float = 5.0,
                 heartbeat_s: float = 1.0, timeout_s: float = 0.8):
        import requests  # lazy import for tests
        self._requests = requests
        self.base = f"http://{host}/rpc"
        self.auth = requests.auth.HTTPDigestAuth("admin", password) if password else None
        self.deadman_s = deadman_s
        self.heartbeat_s = heartbeat_s
        self.timeout_s = timeout_s
        self._last_beat = 0.0
        if heartbeat_s >= deadman_s / 2:
            raise ValueError("heartbeat must be well under the dead-man time")

    def _rpc(self, method: str, **params) -> dict:
        r = self._requests.get(f"{self.base}/{method}", params=params, auth=self.auth,
                               timeout=self.timeout_s)
        r.raise_for_status()
        return r.json()

    def heat(self, on: bool) -> None:
        """Call every loop iteration with the controller's heat request."""
        now = time.monotonic()
        if on:
            if now - self._last_beat >= self.heartbeat_s:
                self._rpc("Switch.Set", id=0, on="true", toggle_after=self.deadman_s)
                self._last_beat = now
        else:
            self._rpc("Switch.Set", id=0, on="false")
            self._last_beat = 0.0

    def status(self) -> PlugStatus:
        s = self._rpc("Switch.GetStatus", id=0)
        return PlugStatus(on=bool(s.get("output")), power_w=float(s.get("apower", 0.0)),
                          voltage_v=float(s.get("voltage", 0.0)),
                          temp_c=(s.get("temperature") or {}).get("tC"))

    def configure_protection(self, power_limit_w: int = 2000) -> None:
        """Belt and braces: let the plug cut on over-power by itself too."""
        self._rpc("Switch.SetConfig", id=0,
                  config=f'{{"power_limit":{power_limit_w},"initial_state":"off","auto_on":false}}')
