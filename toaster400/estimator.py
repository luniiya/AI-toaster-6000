"""Browning estimator and predictive stop law.

The camera gives a noisy lightness reading L* (CIELAB) of the bread surface
about once per second. We track the state x = [L, v] (v = dL/dt, in L*/s)
with a constant-velocity Kalman filter, then stop the heat early enough that
the browning which still happens *after* the power is cut (carry-over: hot
elements, hot cavity, the time you take to open the door) lands the toast on
the target.

    stop when   L_hat + v_hat * tau_c  <=  L_target

tau_c (seconds) is the carry-over time constant. It is learned after every
toast from what the camera saw between "power off" and "toast removed".
Everything here is pure Python so it runs on the Pi and in the simulator
(software-in-the-loop) unchanged.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class KalmanLv:
    """Constant-velocity Kalman filter on lightness."""
    r: float = 0.8 ** 2          # measurement variance (L*^2), from the tile test
    q: float = 0.0006            # process noise on dv/dt (L*^2/s^3), tuned in the simulator
    x: list = field(default_factory=lambda: [0.0, 0.0])
    P: list = field(default_factory=lambda: [[25.0, 0.0], [0.0, 1.0]])
    t: float | None = None
    n: int = 0

    def reset(self, L0: float, t: float) -> None:
        self.x = [L0, 0.0]
        self.P = [[self.r, 0.0], [0.0, 0.05]]
        self.t = t
        self.n = 1

    def update(self, z: float, t: float) -> tuple[float, float]:
        if self.t is None:
            self.reset(z, t)
            return self.x[0], self.x[1]
        dt = max(1e-3, t - self.t)
        self.t = t
        # predict
        L, v = self.x
        L += v * dt
        P = self.P
        q = self.q
        p00 = P[0][0] + dt * (P[1][0] + P[0][1]) + dt * dt * P[1][1] + q * dt ** 3 / 3
        p01 = P[0][1] + dt * P[1][1] + q * dt ** 2 / 2
        p10 = P[1][0] + dt * P[1][1] + q * dt ** 2 / 2
        p11 = P[1][1] + q * dt
        # correct
        s = p00 + self.r
        k0, k1 = p00 / s, p10 / s
        y = z - L
        L += k0 * y
        v += k1 * y
        self.x = [L, v]
        self.P = [[(1 - k0) * p00, (1 - k0) * p01],
                  [p10 - k1 * p00, p11 - k1 * p01]]
        self.n += 1
        return L, v

    @property
    def sigma_v(self) -> float:
        return math.sqrt(max(self.P[1][1], 0.0))


@dataclass
class CarryOver:
    """What happens after the cut, learned toast after toast.

    tau_c  carry-over time constant: tau = (L_at_cut - L_final) / (-v_at_cut), EMA
    bias   run-to-run integral term on the final error (kills the constant
           offset that estimator lag leaves behind)
    """
    tau_c: float = 8.0           # initial guess, seconds (a pop-up toaster is ~5-8 s)
    alpha: float = 0.3           # EMA weight of each new toast
    bias: float = 0.0            # L*, added to the stop threshold
    beta: float = 0.3            # integral gain of the bias learner
    lo: float = 1.0
    hi: float = 90.0

    def learn(self, L_cut: float, v_cut: float, L_final: float, target: float | None = None) -> float:
        if v_cut >= -0.01:                       # was not browning: nothing to learn
            return self.tau_c
        tau = (L_cut - L_final) / (-v_cut)
        tau = min(self.hi, max(self.lo, tau))
        self.tau_c = (1 - self.alpha) * self.tau_c + self.alpha * tau
        if target is not None:
            self.bias = max(-4.0, min(4.0, self.bias + self.beta * (L_final - target)))
        return self.tau_c


@dataclass
class StopLaw:
    target: float                # desired final L*
    carry: CarryOver = field(default_factory=CarryOver)
    v_min: float = -0.02         # L*/s: below this we call it "browning"
    min_samples: int = 10
    backstop_margin: float = 1.5  # raw reading this far past target = stop now

    def should_stop(self, kf: KalmanLv, z_latest: float) -> tuple[bool, str, float]:
        L, v = kf.x
        predicted_final = L + min(v, 0.0) * self.carry.tau_c + self.carry.bias
        if z_latest <= self.target - self.backstop_margin:
            return True, "backstop: measured past target", predicted_final
        if kf.n < self.min_samples or v > self.v_min:
            return False, "waiting for browning", predicted_final
        if predicted_final <= self.target:
            return True, "predicted final reaches target", predicted_final
        return False, "browning", predicted_final
