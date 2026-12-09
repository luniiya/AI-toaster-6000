"""Lumped physics model of a windowed quartz toaster + one bread face.

This is a *toy model with physically motivated structure*, not a validated
food-science model. What is grounded in literature:
  * toasting = drying stage, then Maillard browning (two stages)
  * surface lightness L* follows first-order kinetics toward L_inf, with an
    Arrhenius rate (Ea ~ 66 kJ/mol measured for pastry browning)
  * Maillard browning needs surface temperatures above ~140-155 C
Everything else (fluxes, capacities) is tuned so a cold toaster makes golden
toast in ~2.5 min at 1450 W, which matches published toaster tests. Calibrate
against your own toaster with the data the Pi logs (see report, test T9).

The controller under test is the real `toaster400.controller.Controller`
(software in the loop): this file only provides the plant and the sensors.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

SIGMA = 5.670e-8
R_GAS = 8.314
T_REF = 423.15            # 150 C


def K(c):
    return c + 273.15


@dataclass
class ToasterParams:
    P_nom: float = 1450.0     # W at 230 V
    V_nom: float = 230.0
    q_max: float = 8000.0     # W/m2 radiant flux absorbed by a bread face at full output
    tau_on: float = 6.0       # s, quartz element warm-up
    tau_off: float = 3.0
    C_b: float = 1800.0       # J/K, reflectors + inner glass + guides ("the slot")
    frac_b: float = 0.30      # share of electrical power that heats that structure
    G_b: float = 3.0          # W/K structure losses to the room
    h_air: float = 18.0       # W/m2K convection inside the slot
    air_rise: float = 90.0    # K, air near the elements above the structure temp
    h_room: float = 12.0      # W/m2K after the pop
    F_struct: float = 0.5     # view factor bread face -> hot structure
    eps: float = 0.9
    T_room: float = 21.0
    pop_delay: float = 0.35   # s between power cut and bread leaving the slot


@dataclass
class BreadParams:
    L0: float = 76.0          # untoasted crumb lightness
    L_inf: float = 26.0       # lightness the surface tends to if left forever
    water: float = 0.16       # kg/m2 to evaporate before the surface can brown
    C_s: float = 1100.0       # J/m2K, surface layer (about 1.5 mm of crumb)
    G_i: float = 38.0         # W/m2K conduction into the crumb
    C_i: float = 6000.0       # J/m2K, crumb interior (half a slice)
    k150: float = 0.034 / 60  # 1/s at 150 C (pastry value x2, see report)
    Ea: float = 66e3          # J/mol
    wet_factor: float = 0.04  # browning slowdown while the surface is still wet


def k_brown(T_c: float, b: BreadParams) -> float:
    return b.k150 * math.exp(-b.Ea / R_GAS * (1.0 / K(T_c) - 1.0 / T_REF))


@dataclass
class ToasterSim:
    tp: ToasterParams = field(default_factory=ToasterParams)
    bp: BreadParams = field(default_factory=BreadParams)
    V: float = 230.0
    Tb0: float = 21.0          # structure temperature at start (warm toaster = previous toast)
    rate_mult: float = 1.0
    seed: int = 0
    meas_sigma: float = 0.7    # L* noise per measurement (from the reference-chip test)

    def __post_init__(self):
        self.rng = random.Random(self.seed)
        self.t = 0.0
        self.phi = 0.0
        self.Tb = self.Tb0
        self.Ts = self.tp.T_room
        self.Ti = self.tp.T_room
        self.w = self.bp.water
        self.L = self.bp.L0
        self.on = False
        self.popped_at = None
        self.cut_at = None
        self.energy_J = 0.0
        self.tc = self.tp.T_room

    @property
    def pf(self) -> float:
        return (self.V / self.tp.V_nom) ** 2

    def air_temp(self) -> float:
        return self.Tb + self.tp.air_rise * self.phi

    def set_power(self, on: bool) -> None:
        if self.on and not on and self.cut_at is None:
            self.cut_at = self.t
        self.on = on

    def step(self, dt: float) -> None:
        tp, bp = self.tp, self.bp
        if self.cut_at is not None and self.popped_at is None and self.t - self.cut_at >= tp.pop_delay:
            self.popped_at = self.t
        in_slot = self.popped_at is None
        # elements
        target = self.pf if self.on else 0.0
        tau = tp.tau_on if target > self.phi else tp.tau_off
        self.phi += (target - self.phi) * (1 - math.exp(-dt / tau))
        P = tp.P_nom * self.pf if self.on else 0.0
        self.energy_J += P * dt
        # slot structure
        self.Tb += (tp.frac_b * P - tp.G_b * (self.Tb - tp.T_room)) / tp.C_b * dt
        # bread surface energy balance (W/m2)
        if in_slot:
            q = (tp.q_max * self.phi
                 + tp.h_air * (self.air_temp() - self.Ts)
                 + tp.eps * SIGMA * tp.F_struct * (K(self.Tb) ** 4 - K(self.Ts) ** 4))
        else:
            q = (tp.h_room * (tp.T_room - self.Ts)
                 + tp.eps * SIGMA * (K(tp.T_room) ** 4 - K(self.Ts) ** 4))
        q -= bp.G_i * (self.Ts - self.Ti)
        self.Ti = min(100.0, self.Ti + bp.G_i * (self.Ts - self.Ti) / bp.C_i * dt)
        if self.w > 0 and self.Ts >= 100.0 and q > 0:
            self.w -= q * dt / 2.257e6
            self.Ts = 100.0
        else:
            self.Ts += q / bp.C_s * dt
        # thermocouple bead (first-order lag, tau ~ 4 s for a glass-braid bead)
        self.tc += (0.75 * self.air_temp() + 0.25 * tp.T_room - self.tc) * (1 - math.exp(-dt / 4.0))
        # browning
        g = 1.0 if self.w <= 0 else bp.wet_factor
        k = k_brown(self.Ts, bp) * self.rate_mult * g
        self.L = bp.L_inf + (self.L - bp.L_inf) * math.exp(-k * dt)
        self.t += dt

    def measure_L(self) -> float:
        return self.L + self.rng.gauss(0.0, self.meas_sigma)

    def thermocouple(self) -> float:
        # exhaust air at the slot end; reads low by design (it is not in the beam)
        return self.tc + self.rng.gauss(0, 0.5)


def run_toast(strategy: str, sim: ToasterSim, target: float, controller=None, timer_s: float = 150.0,
              dt: float = 0.05, frame_dt: float = 0.5, after_s: float = 30.0, trace: bool = False):
    """Run one toast. strategy: 'timer' | 'threshold' | 'predictive'.

    Returns dict(final_L, t_cut, energy_Wh, trace...). For 'predictive' the
    Controller instance carries the learned carry-over between toasts.
    """
    from toaster400.controller import Controller, Tick, State
    from toaster400.estimator import KalmanLv

    tr = {"t": [], "Ts": [], "Tair": [], "Tb": [], "L": [], "Lm": [], "Lh": [], "heat": [], "tc": []}
    sim.set_power(True)
    ctl = None
    kf = None
    if strategy == "predictive":
        ctl = controller or Controller(target_L=target)
        ctl.set_target(target)          # lever goes down at t=0: the plug meter sees it
    elif strategy == "threshold":
        kf = KalmanLv()
    next_frame = 0.0
    last_frame_t = None
    Lm = None
    while True:
        if sim.t >= next_frame and sim.popped_at is None:
            Lm = sim.measure_L()
            last_frame_t = sim.t
            next_frame += frame_dt
            heat = sim.on
            if strategy == "timer":
                heat = sim.t < timer_s
            elif strategy == "threshold":
                Lh, _ = kf.update(Lm, sim.t)
                if Lh <= target:
                    heat = False
            else:
                k = Tick(t=sim.t, tc_c=sim.thermocouple(), tc_fault=None, L=Lm, frame_t=last_frame_t,
                         bread_present=True, plug_power_w=(sim.tp.P_nom * sim.pf if sim.on else 0.0),
                         plug_on=sim.on)
                heat = ctl.step(k) and sim.on
            if sim.on and not heat:
                sim.set_power(False)
            if trace:
                tr["Lm"].append((sim.t, Lm))
                if strategy == "predictive":
                    tr["Lh"].append((sim.t, ctl.last_L if ctl.last_L is not None else Lm))
                elif strategy == "threshold":
                    tr["Lh"].append((sim.t, kf.x[0]))
        sim.step(dt)
        if trace and int(round(sim.t / dt)) % 4 == 0:
            tr["t"].append(sim.t)
            tr["Ts"].append(sim.Ts)
            tr["Tair"].append(sim.air_temp())
            tr["Tb"].append(sim.Tb)
            tr["L"].append(sim.L)
            tr["heat"].append(1.0 if sim.on else 0.0)
            tr["tc"].append(sim.thermocouple())
        if sim.popped_at is not None and sim.t - sim.popped_at >= after_s:
            break
        if sim.t > 600:
            break
    out = {"final_L": sim.L, "t_cut": sim.cut_at, "energy_Wh": sim.energy_J / 3600.0, "Tb_end": sim.Tb}
    if strategy == "predictive":
        # what the camera saw of the popped toast feeds the carry-over learner
        ctl.step(Tick(t=sim.t, tc_c=sim.thermocouple(), tc_fault=None, L=sim.measure_L(), frame_t=sim.t,
                      bread_present=True, plug_power_w=0.0, plug_on=False))
        ctl.step(Tick(t=sim.t + 0.1, tc_c=sim.thermocouple(), tc_fault=None, L=None, frame_t=None,
                      bread_present=False, plug_power_w=0.0, plug_on=False))
        out["tau_c"] = ctl.carry.tau_c
        out["controller"] = ctl
        out["log"] = list(ctl.log)
        out["aborted"] = [e for e in ctl.log if e["event"] == "abort"]
        out["state"] = ctl.state.value
    if trace:
        out["trace"] = tr
    return out


def cool_down(sim_like_Tb: float, seconds: float, tp: ToasterParams | None = None) -> float:
    """Structure temperature after `seconds` idle (exponential decay to room)."""
    tp = tp or ToasterParams()
    tau = tp.C_b / tp.G_b
    return tp.T_room + (sim_like_Tb - tp.T_room) * math.exp(-seconds / tau)
