"""Toast state machine + software interlocks (pure logic, no I/O).

The toaster is used like a normal toaster: the plug stays ON while ready, you
push the lever, the plug's power meter sees the elements switch on, and from
then on the AI decides when to stop: it cuts the plug, the toaster's latch
magnet lets go and the toast pops.

States
  READY     plug ON, waiting for the lever (power > lever_w)
  TOASTING  vision + estimator decide when to cut
  DONE      plug OFF (toast popped), watching carry-over, back to READY when
            the toast is taken out or after a timeout
  ABORT     plug OFF, latched until a human acknowledges

This is layer 2 of 4 of the safety design. Layers 0-1 are dumb hardware: the
toaster's own browning timer, thermal fuse and latch; the plug's toggle_after
dead-man timer. If this code hangs, the plug turns the toaster off by itself.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .estimator import CarryOver, KalmanLv, StopLaw


class State(str, Enum):
    READY = "READY"
    TOASTING = "TOASTING"
    DONE = "DONE"
    ABORT = "ABORT"


@dataclass
class Limits:
    lever_w: float = 600.0               # plug power that means "lever is down"
    lever_s: float = 0.5
    stopped_w: float = 50.0              # power gone while toasting: toaster stopped itself
    stopped_s: float = 2.0
    t_slot_abort_c: float = 260.0        # exhaust thermocouple at the slot end
    dtdt_abort_c_per_s: float = 4.0      # sustained rise rate => flames
    dtdt_window_s: float = 5.0
    dtdt_arm_s: float = 30.0             # ignore the normal fast rise at switch-on
    camera_stale_s: float = 3.0
    grace_s: float = 3.0                 # after the lever: time to get the first frames
    burnt_L: float = 38.0                # anything darker than this = burning
    toast_max_s: float = 360.0           # hard cap per toast (the toaster's own timer is the next backstop)
    relay_weld_w: float = 30.0           # power seen while commanded off
    relay_weld_s: float = 3.0
    pop_hold_s: float = 3.0              # minimum off time after a cut
    done_timeout_s: float = 90.0


@dataclass
class Tick:
    """One control-loop sample (all times in seconds, monotonic)."""
    t: float
    tc_c: float | None                   # thermocouple, None if faulted
    tc_fault: str | None                 # 'open', 'short_gnd', 'short_vcc' or None
    L: float | None                      # bread lightness from vision, None if no valid frame
    frame_t: float | None                # timestamp of that frame
    bread_present: bool | None           # vision: bread in the window?
    plug_power_w: float | None           # from the smart plug meter
    plug_on: bool | None                 # relay state reported by the plug


@dataclass
class Controller:
    target_L: float = 62.0
    limits: Limits = field(default_factory=Limits)
    carry: CarryOver = field(default_factory=CarryOver)
    state: State = State.READY
    reason: str = "boot"
    power: bool = True                   # requested plug output
    t_start: float = 0.0
    t_cut: float | None = None
    L_cut: float | None = None
    v_cut: float | None = None
    last_L: float | None = None
    _kf: KalmanLv = field(default_factory=KalmanLv)
    _law: StopLaw | None = None
    _tc_hist: list = field(default_factory=list)
    _weld_since: float | None = None
    _lever_since: float | None = None
    _stopped_since: float | None = None
    log: list = field(default_factory=list)

    # ---- commands from the UI ---------------------------------------------
    def set_target(self, target_L: float) -> None:
        self.target_L = float(target_L)

    def external_fault(self, t: float, why: str) -> None:
        """Called by the I/O layer (plug unreachable, camera died, ...)."""
        self._abort(t, why)

    def acknowledge(self, t: float) -> None:
        if self.state in (State.ABORT, State.DONE):
            self._event(t, "ack", from_state=self.state.value)
            self._ready(t, "acknowledged")

    # ---- main step ----------------------------------------------------------
    def step(self, k: Tick) -> bool:
        """Advance one tick. Returns the plug request (True = plug on)."""
        self._check_weld(k)
        if self.state is State.READY:
            self._ready_step(k)
        elif self.state is State.TOASTING:
            self._check_interlocks(k)
            if self.state is State.TOASTING:
                self._toasting(k)
        elif self.state is State.DONE:
            self._done(k)
        return self.power

    # ---- internals -------------------------------------------------------------
    def _ready(self, t, why):
        self.state, self.reason, self.power = State.READY, why, True
        self._lever_since = None

    def _abort(self, t: float, why: str) -> None:
        if self.state is not State.ABORT:
            self._event(t, "abort", why=why)
        self.state, self.reason, self.power = State.ABORT, why, False

    def _check_weld(self, k: Tick) -> None:
        # power flows although we asked for off: the one fault the dead-man can't fix
        L = self.limits
        if not self.power and k.plug_power_w is not None and k.plug_power_w > L.relay_weld_w:
            self._weld_since = self._weld_since if self._weld_since is not None else k.t
            if k.t - self._weld_since >= L.relay_weld_s:
                self._abort(k.t, "RELAY WELDED: unplug at the wall")
        else:
            self._weld_since = None

    def _ready_step(self, k: Tick) -> None:
        self.power = True
        if k.plug_power_w is not None and k.plug_power_w > self.limits.lever_w:
            self._lever_since = self._lever_since if self._lever_since is not None else k.t
            if k.t - self._lever_since >= self.limits.lever_s:
                self._start(k.t)
        else:
            self._lever_since = None

    def _start(self, t: float) -> None:
        self._kf = KalmanLv()
        self._law = StopLaw(target=self.target_L, carry=self.carry)
        self._tc_hist = []
        self._stopped_since = None
        self.state, self.reason, self.power = State.TOASTING, "lever down", True
        self.t_start, self.t_cut = t, None
        self._event(t, "start", target=self.target_L, tau_c=round(self.carry.tau_c, 1))

    def _check_interlocks(self, k: Tick) -> None:
        L = self.limits
        if k.tc_fault:
            return self._abort(k.t, f"thermocouple fault: {k.tc_fault}")
        if k.tc_c is not None:
            if k.tc_c >= L.t_slot_abort_c:
                return self._abort(k.t, f"over-temperature {k.tc_c:.0f} C")
            self._tc_hist.append((k.t, k.tc_c))
            self._tc_hist = [(t, c) for (t, c) in self._tc_hist if k.t - t <= L.dtdt_window_s]
            if len(self._tc_hist) >= 2 and k.t - self.t_start >= L.dtdt_arm_s:
                (t0, c0), (t1, c1) = self._tc_hist[0], self._tc_hist[-1]
                if t1 - t0 >= L.dtdt_window_s * 0.8 and (c1 - c0) / (t1 - t0) > L.dtdt_abort_c_per_s:
                    return self._abort(k.t, "temperature rising too fast (flames?)")
        in_grace = k.t - self.t_start < L.grace_s
        last_seen = max(k.frame_t if k.frame_t is not None else -1e9, self.t_start)
        if k.t - last_seen > L.camera_stale_s:
            return self._abort(k.t, "camera stale: can't see, won't toast")
        if k.bread_present is False and not in_grace:
            return self._abort(k.t, "nothing in the slot")
        if k.L is not None and k.L < L.burnt_L:
            return self._abort(k.t, f"burning (L*={k.L:.1f})")
        if k.t - self.t_start > L.toast_max_s:
            return self._abort(k.t, "max toast time")
        # the toaster stopped by itself (cancel button, its own timer, lever lifted)
        if k.plug_power_w is not None and k.plug_power_w < L.stopped_w:
            self._stopped_since = self._stopped_since if self._stopped_since is not None else k.t
            if k.t - self._stopped_since >= L.stopped_s:
                self._event(k.t, "toaster_stopped")
                self.state, self.reason, self.power = State.DONE, "toaster stopped itself", False
                self.t_cut, self.L_cut, self.v_cut = k.t, None, None
        else:
            self._stopped_since = None

    def _toasting(self, k: Tick) -> None:
        if k.L is None or k.frame_t is None:
            return
        Lh, v = self._kf.update(k.L, k.frame_t)
        self.last_L = Lh
        stop, why, pred = self._law.should_stop(self._kf, k.L)
        if stop:
            self.state, self.reason, self.power = State.DONE, why, False
            self.t_cut, self.L_cut, self.v_cut = k.t, Lh, v
            self._event(k.t, "cut", L=round(Lh, 2), v=round(v, 4), predicted=round(pred, 2), why=why)

    def _done(self, k: Tick) -> None:
        self.power = False
        if k.L is not None and k.frame_t is not None and k.bread_present:
            Lh, _ = self._kf.update(k.L, k.frame_t)
            self.last_L = Lh
        held = self.t_cut is None or k.t - self.t_cut >= self.limits.pop_hold_s
        removed = k.bread_present is False
        timed_out = self.t_cut is not None and k.t - self.t_cut > self.limits.done_timeout_s
        if held and (removed or timed_out):
            if self.L_cut is not None and self.last_L is not None:
                tau = self.carry.learn(self.L_cut, self.v_cut, self.last_L, self.target_L)
                self._event(k.t, "learned", L_final=round(self.last_L, 2), tau_c=round(tau, 1),
                            bias=round(self.carry.bias, 2))
            self._ready(k.t, "toast removed" if removed else "done timeout")

    @property
    def secs_left(self) -> float | None:
        if self.state is not State.TOASTING or self._kf.n < 6 or self._kf.x[1] > -0.02:
            return None
        return max(0.0, (self._kf.x[0] - self.target_L) / -self._kf.x[1] - self.carry.tau_c)

    def _event(self, t: float, kind: str, **kw) -> None:
        self.log.append({"t": round(t, 2), "event": kind, **kw})
