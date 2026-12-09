"""TOASTER-400 engineering numbers + simulation + figures.

Every number the report quotes is computed here and written to
report/data.json, so the report can't drift from the maths. Run from the
repo root:  python3 analysis/engineering.py
"""
from __future__ import annotations

import json
import math
import os
import random
import statistics as st
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from toastsim import (BreadParams, ToasterParams, ToasterSim, cool_down, k_brown,  # noqa: E402
                      run_toast, SIGMA)
from toaster400.controller import Controller  # noqa: E402

FIG = os.path.join(ROOT, "report", "figures")
os.makedirs(FIG, exist_ok=True)
D: dict = {}

# ---------------------------------------------------------------------------
# style
# ---------------------------------------------------------------------------
INK = "#1d1d1f"
TOAST = "#C8781E"
TEAL = "#1F7A8C"
RED = "#C0392B"
GREY = "#8a8a8f"
LIGHT = "#e9e6e1"
plt.rcParams.update({
    "font.family": "Inter", "font.size": 9.5, "axes.titlesize": 10.5, "axes.titleweight": "semibold",
    "axes.labelsize": 9.5, "axes.edgecolor": "#b9b6b0", "axes.linewidth": 0.8, "axes.grid": True,
    "grid.color": "#ece9e4", "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": "#55555a", "ytick.color": "#55555a", "legend.frameon": False, "figure.dpi": 150,
    "svg.fonttype": "path",
})


def save(fig, name):
    fig.savefig(os.path.join(FIG, name), bbox_inches="tight", transparent=False, facecolor="white")
    plt.close(fig)


def r(x, n=1):
    return round(x, n)


# ---------------------------------------------------------------------------
# 1. energy budget of one toast
# ---------------------------------------------------------------------------
m_slice, cp_wet, dT_bulk = 30.0, 2.7, 70.0           # g, J/gK, K
water_evap, h_fg = 3.0, 2257.0                        # g per slice, J/g
crust_m, cp_dry, dT_crust = 3.0, 1.5, 70.0
E_sens = m_slice * cp_wet * dT_bulk
E_evap = water_evap * h_fg
E_crust = crust_m * cp_dry * dT_crust
E_slice = E_sens + E_evap + E_crust
P_toaster = 1450.0
t_toast_nom = None   # filled from the simulation below
D["energy"] = dict(m_slice_g=m_slice, cp=cp_wet, dT=dT_bulk, E_sens_kJ=r(E_sens / 1e3), E_evap_kJ=r(E_evap / 1e3),
                   E_crust_kJ=r(E_crust / 1e3), E_slice_kJ=r(E_slice / 1e3), E_two_kJ=r(2 * E_slice / 1e3),
                   E_two_Wh=r(2 * E_slice / 3600))

# ---------------------------------------------------------------------------
# 2. the H100 question
# ---------------------------------------------------------------------------
Ta = 20.0
h100 = dict(tdp_sxm_w=700, tdp_pcie_w=350, t_maxop_c=85, t_slow_c=89, t_shut_c=92, price_usd=31000,
            maillard_c=155, toast_surface_lo=155, toast_surface_hi=190)
carnot_elem = 1 - (Ta + 273.15) / (900 + 273.15)
cop = 1.9                                            # EPFL/SINTEF: 150 C steam from 50 C waste heat
Q_src = h100["tdp_sxm_w"]
Q_hot = Q_src * cop / (cop - 1)
W_comp = Q_hot - Q_src
bp = BreadParams()
L_gold = 62.0
need = math.log((bp.L0 - bp.L_inf) / (L_gold - bp.L_inf))


def t_to_gold(Tc):
    return need / k_brown(Tc, bp)


hours_80 = 1.0
dL_80 = (bp.L0 - bp.L_inf) * (1 - math.exp(-k_brown(80.0, bp) * 3600 * hours_80))
price_kwh = 0.2001
h100.update(dict(carnot_gpu=r(1 - (Ta + 273.15) / (h100["t_maxop_c"] + 273.15), 3), carnot_elem=r(carnot_elem, 3),
                 hp_cop=cop, hp_Q_hot_w=round(Q_hot), hp_W_comp_w=round(W_comp),
                 t_gold_80c_h=r(t_to_gold(80) / 3600, 0), t_gold_150c_min=r(t_to_gold(150) / 60, 1),
                 t_gold_190c_s=round(t_to_gold(190)), t_gold_220c_s=round(t_to_gold(220)),
                 dL_1h_80c=r(dL_80, 2), rate_ratio_190_vs_85=round(k_brown(190, bp) / k_brown(85, bp)),
                 kwh_5min=r(h100["tdp_sxm_w"] * 300 / 3.6e6, 3), eur_5min=r(h100["tdp_sxm_w"] * 300 / 3.6e6 * price_kwh, 3),
                 capex_per_toast_usd=round(31000 / (5 * 365))))
D["h100"] = h100

fig, ax = plt.subplots(figsize=(6.6, 3.2))
Ts = [60 + i for i in range(0, 191)]
ax.semilogy(Ts, [t_to_gold(T) / 60 for T in Ts], color=TOAST, lw=2.2)
ax.axvspan(60, h100["t_shut_c"], color=TEAL, alpha=0.10)
ax.axvspan(155, 190, color=TOAST, alpha=0.12)
ax.axvline(h100["t_maxop_c"], color=TEAL, lw=1.2, ls="--")
ax.axvline(150, color=GREY, lw=1.0, ls=":")
ax.text(62.5, 0.9, "H100 can't get\nhotter than its\nown die (85-92 °C)", color=TEAL, fontsize=8, va="top")
ax.text(152, 300, "heat pump\nceiling\n~150 °C", color=GREY, fontsize=8, va="top")
ax.text(157, 1500, "toaster surface\n155-190 °C", color=TOAST, fontsize=8, va="top")
ax.annotate(f"{h100['t_gold_80c_h']:.0f} h", xy=(80, t_to_gold(80) / 60), xytext=(95, t_to_gold(80) / 60 * 3),
            arrowprops=dict(arrowstyle="-", color=INK, lw=0.7), fontsize=8.5)
ax.annotate(f"{h100['t_gold_190c_s']} s", xy=(190, t_to_gold(190) / 60), xytext=(205, t_to_gold(190) / 60 * 6),
            arrowprops=dict(arrowstyle="-", color=INK, lw=0.7), fontsize=8.5)
ax.set_xlim(60, 250)
ax.set_ylim(0.15, 3000)
ax.set_xlabel("bread surface temperature held constant (°C)")
ax.set_ylabel("time to golden, L* 76 → 62 (min)")
ax.set_title("Browning time vs surface temperature (first-order L*, Ea = 66 kJ/mol)", loc="left")
save(fig, "h100_kinetics.svg")

# heat-pump loop: the only legal way to lift GPU heat above its own temperature
Th, Tc_ = 150 + 273.15, 50 + 273.15
D["h100"]["carnot_cop"] = r(Th / (Th - Tc_), 2)
fig, ax = plt.subplots(figsize=(6.6, 2.9))
ax.set_xlim(0, 10)
ax.set_ylim(0, 4.6)
ax.axis("off")
ax.grid(False)


def node(x, y, w, h, title, sub, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.18", fc=color, ec="none"))
    ax.text(x + w / 2, y + h * 0.62, title, ha="center", va="center", fontsize=9.5, weight="semibold", color="white")
    ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=7.8, color="white")


node(0.5, 0.35, 2.9, 1.15, "Evaporator", "refrigerant boils at ~45 °C", TEAL)
node(6.6, 0.35, 2.9, 1.15, "Compressor", f"+{h100['hp_W_comp_w']} W electricity", INK)
node(6.6, 3.0, 2.9, 1.15, "Condenser", "gives off heat at ~150 °C", TOAST)
node(0.5, 3.0, 2.9, 1.15, "Expansion valve", "pressure drop: cold again", GREY)
kw = dict(arrowstyle="-|>", color=INK, lw=1.4, mutation_scale=14)
ax.annotate("", xy=(6.55, 0.92), xytext=(3.45, 0.92), arrowprops=kw)
ax.annotate("", xy=(8.05, 2.95), xytext=(8.05, 1.55), arrowprops=kw)
ax.annotate("", xy=(3.45, 3.57), xytext=(6.55, 3.57), arrowprops=kw)
ax.annotate("", xy=(1.95, 1.55), xytext=(1.95, 2.95), arrowprops=kw)
ax.text(5.0, 1.12, "low-pressure vapour", ha="center", fontsize=7.8, color=GREY)
ax.text(5.0, 3.77, "hot liquid", ha="center", fontsize=7.8, color=GREY)
ax.text(5.0, 0.12, f"GPU coolant (~50 °C) in: {h100['tdp_sxm_w']} W", ha="center", fontsize=8.5, color=TEAL)
ax.text(5.0, 4.45, f"into the toaster: {h100['hp_Q_hot_w']} W at 150 °C", ha="center", fontsize=8.5, color=TOAST, weight="semibold")
ax.text(5.0, 2.25, f"COP = Q_hot / W = 1.9 (simulated cycle)\nCarnot limit = T_hot / (T_hot - T_cold) = {D['h100']['carnot_cop']}",
        ha="center", va="center", fontsize=8.2, color=INK)
save(fig, "heatpump.svg")

# ---------------------------------------------------------------------------
# 3. electrical + relay life
# ---------------------------------------------------------------------------
V, Vhi = 230.0, 253.0
P = P_toaster
I = P / V
P_hi = P * (Vhi / V) ** 2
I_hi = P_hi / Vhi
plug = dict(i_max=12.0, p_max=2500.0, cycles=10000)
per_toast = 2
toasts = plug["cycles"] / per_toast
pi_cycle_window = 10.0
dt_reg = 120.0
cyc_reg = 2 * dt_reg / pi_cycle_window
D["elec"] = dict(P=P, V=V, I=r(I, 2), Vhi=Vhi, P_hi=round(P_hi), I_hi=r(I_hi, 2), I_margin=r(plug["i_max"] / I_hi, 2),
                 P_margin_pct=round(100 * P_hi / plug["p_max"]), plug_i=plug["i_max"], plug_p=plug["p_max"],
                 relay_cycles=plug["cycles"], per_toast=per_toast, toasts=round(toasts),
                 years_2_per_day=r(toasts / (2 * 365), 1), pwm_cycles_per_toast=round(cyc_reg),
                 pwm_toasts=round(plug["cycles"] / cyc_reg), pwm_months_2_per_day=r(plug["cycles"] / cyc_reg / 2 / 30, 1),
                 deadman_s=5, heartbeat_s=1)

# ---------------------------------------------------------------------------
# 4. optics: field of view, pixels on bread, glare geometry
# ---------------------------------------------------------------------------
TW = 0.18
z_feet = 0.012 + 0.008
cam = dict(y=-0.203, z=0.146)
glass_outer_y, glass_inner_y = -(TW / 2 - 0.004), -(TW / 2 - 0.011)
led = dict(y=-0.205 + 0.0355, z=0.150 + 0.056)
bread_top_z = z_feet + 0.046 + 0.108
bread_bot_z = z_feet + 0.046
d_bread = 0 - cam["y"]
hfov, vfov = 102.0, 67.0
width_cov = 2 * d_bread * math.tan(math.radians(hfov / 2))
px_w = 1536
px_per_mm = px_w * (0.262 / width_cov) / 262.0


def mirror_elev(pane_y):
    img_y = 2 * pane_y - led["y"]
    return math.degrees(math.atan2(led["z"] - cam["z"], img_y - cam["y"]))


el_top = math.degrees(math.atan2(bread_top_z - cam["z"], 0 - cam["y"]))
el_bot = math.degrees(math.atan2(bread_bot_z - cam["z"], 0 - cam["y"]))
D["optics"] = dict(d_bread_mm=round(d_bread * 1000), hfov=hfov, vfov=vfov, width_cov_mm=round(width_cov * 1000),
                   bread_frac=r(0.262 / width_cov, 2), px_per_mm=r(px_per_mm, 1),
                   glare_outer_deg=r(mirror_elev(glass_outer_y), 1), glare_inner_deg=r(mirror_elev(glass_inner_y), 1),
                   bread_top_deg=r(el_top, 1), bread_bot_deg=r(el_bot, 1),
                   glare_margin_deg=r(min(mirror_elev(glass_outer_y), mirror_elev(glass_inner_y)) - el_top, 1))

# side-section schematic of the visor optics
fig, ax = plt.subplots(figsize=(6.8, 3.3))
ax.set_aspect("equal")
ax.axis("off")
mm = 1000
# toaster window panes and bread
for gy, lab in ((glass_outer_y, "outer pane"), (glass_inner_y, None)):
    ax.add_patch(Rectangle((gy * mm - 2, 32 + z_feet * mm - 20), 4, 166, color="#9cc3d4", alpha=0.8))
ax.add_patch(Rectangle((-6.5, bread_bot_z * mm), 13, 108, color=TOAST, alpha=0.9))
ax.add_patch(Rectangle((-60, 70 + z_feet * mm - 20), 8, 8, color="#ff8a3d"))
ax.add_patch(Rectangle((-60, 182 + z_feet * mm - 20), 8, 8, color="#ff8a3d"))
ax.text(-44, 38, "quartz\nelements", fontsize=7.5, color="#c8641a", ha="left")
ax.text(-4, bread_bot_z * mm - 14, "bread", fontsize=8, ha="center", color=INK)
ax.text(glass_outer_y * mm - 2, 15, "double-glazed\nwindow", fontsize=7.5, ha="center", color="#3a7a95")
# visor
vx = -205
ax.add_patch(FancyBboxPatch((vx - 34, 104), 34, 92, boxstyle="round,pad=0,rounding_size=12", color="#2b2d31"))
ax.add_patch(Rectangle((vx - 38, 117), 4, 66, color="#000000"))
ax.add_patch(Rectangle((vx + 1, 120), 2, 52, color="#c9ccd1"))
ax.add_patch(Rectangle((vx - 30, 139), 10, 14, color="#2f8f3a"))
ax.text(vx - 70, 150, "OLED\neyes", fontsize=7.5, color=INK, ha="center")
ax.annotate("", xy=(vx - 38, 150), xytext=(vx - 58, 150), arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.8))
ax.text(vx - 20, 92, "visor", fontsize=7.5, color="white", ha="center")
ax.text(vx + 10, 98, "polished\nshield", fontsize=7, color=GREY, ha="left")
# camera FOV wedge (vertical)
cz = cam["z"] * mm
cyy = cam["y"] * mm
for el in (el_top, el_bot):
    ax.plot([cyy, 0], [cz, cz + math.tan(math.radians(el)) * (0 - cyy)], color=TEAL, lw=1.1)
ax.fill([cyy, 0, 0], [cz, cz + math.tan(math.radians(el_top)) * (-cyy), cz + math.tan(math.radians(el_bot)) * (-cyy)],
        color=TEAL, alpha=0.08)
ax.text(-120, 118, f"bread ROI\n{el_bot:.0f}° to +{el_top:.0f}°", fontsize=7.5, color=TEAL)
# LED and its glass reflection
lx, lz = led["y"] * mm, led["z"] * mm
ax.add_patch(Rectangle((lx - 4, lz - 2), 8, 5, color="#f7d34a"))
ax.text(lx - 5, lz + 10, "LED bar", fontsize=7.5, color="#9a7a00")
hit_y = glass_outer_y * mm
# ray from LED mirror image to camera, intersecting the pane
img_y = 2 * glass_outer_y * mm - lx
t = (hit_y - cyy) / (img_y - cyy)
hz = cz + t * (lz - cz)
ax.plot([lx, hit_y], [lz, hz], color="#e0b000", lw=1.0, ls="--")
ax.plot([hit_y, cyy], [hz, cz], color="#e0b000", lw=1.0, ls="--")
ax.text(-286, 236, f"LED glare seen at +{mirror_elev(glass_outer_y):.0f}°: outside the bread ROI (margin {D['optics']['glare_margin_deg']:.0f}°)",
        fontsize=7.5, color="#9a7a00")
ax.plot([cyy, 0], [z_feet * mm - 6, z_feet * mm - 6], color=GREY, lw=0.8)
ax.text((cyy) / 2, z_feet * mm - 16, f"{round(d_bread * 1000)} mm camera → bread", fontsize=7.5, ha="center", color=GREY)
ax.set_xlim(-290, 75)
ax.set_ylim(-5, 255)
ax.set_title("Side section: visor, window, bread (to scale, mm)", loc="left")
save(fig, "optics_section.svg")

# ---------------------------------------------------------------------------
# 5. camera thermal: steady-state temperature vs outer-glass temperature
# ---------------------------------------------------------------------------
def vf_parallel_rect(a, b, c):
    """Differential area -> parallel rectangle (a x b), normal through a corner."""
    A, B = a / c, b / c
    return (A / math.sqrt(1 + A * A) * math.atan(B / math.sqrt(1 + A * A))
            + B / math.sqrt(1 + B * B) * math.atan(A / math.sqrt(1 + B * B))) / (2 * math.pi)


gap = abs(glass_outer_y - cam["y"])
win_w, win_h = 0.30, 0.166
F = 4 * vf_parallel_rect(win_w / 2, win_h / 2, gap)
A_face = 0.025 * 0.024
A_tot = 2 * A_face + 4 * 0.025 * 0.010
alpha = 0.9
P_self = 0.25
T_amb = 30.0
ap_frac = math.pi * 0.007 ** 2 / A_face


def t_cam(Tg, h, shielded):
    Fe = F * (ap_frac if shielded else 1.0)
    lo, hi = T_amb, 400.0
    for _ in range(80):
        Tc = (lo + hi) / 2
        gain = P_self + alpha * Fe * SIGMA * ((Tg + 273.15) ** 4 - (Tc + 273.15) ** 4) * A_face
        loss = h * A_tot * (Tc - T_amb)
        lo, hi = (Tc, hi) if gain > loss else (lo, Tc)
    return Tc


Tgs = list(range(40, 161, 5))
cfg = [("bare camera, still air", 10.0, False, RED), ("polished shield", 10.0, True, TOAST),
       ("shield + 30 mm fan", 40.0, True, TEAL)]
fig, ax = plt.subplots(figsize=(6.6, 3.0))
for lab, h, sh, c in cfg:
    ax.plot(Tgs, [t_cam(T, h, sh) for T in Tgs], color=c, lw=2, label=lab)
ax.axhline(50, color=INK, lw=1, ls="--")
ax.text(41, 51.5, "Camera Module 3 max operating temperature 50 °C", fontsize=8)
ax.set_xlabel("outer window glass temperature (°C)  ← measure yours in test T3")
ax.set_ylabel("camera board (°C)")
ax.set_ylim(25, 110)
ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.93))
ax.set_title(f"Camera steady state, {round(gap * 1000)} mm from the glass, {T_amb:.0f} °C air", loc="left")
save(fig, "camera_thermal.svg")
D["thermal"] = dict(gap_mm=round(gap * 1000), F=r(F, 3), ap_frac=r(ap_frac, 2), P_self=P_self, T_amb=T_amb,
                    bare_at_100=r(t_cam(100, 10, False)), shield_at_100=r(t_cam(100, 10, True)),
                    fan_at_100=r(t_cam(100, 40, True)), fan_at_150=r(t_cam(150, 40, True)),
                    bare_at_150=r(t_cam(150, 10, False)),
                    max_glass_bare=max([T for T in Tgs if t_cam(T, 10, False) <= 50], default=None),
                    max_glass_fan=max([T for T in Tgs if t_cam(T, 40, True) <= 50], default=None))

# ---------------------------------------------------------------------------
# 6. simulation: nominal toast, back-to-back toasts, Monte Carlo
# ---------------------------------------------------------------------------
TARGET = 62.0


def calibrate_timer():
    lo, hi = 60.0, 260.0
    for _ in range(30):
        mid = (lo + hi) / 2
        out = run_toast("timer", ToasterSim(seed=1, meas_sigma=0.0), TARGET, timer_s=mid)
        lo, hi = (mid, hi) if out["final_L"] > TARGET else (lo, mid)
    return (lo + hi) / 2


T_TIMER = calibrate_timer()


def random_conditions(rng):
    return dict(Tb0=rng.uniform(21, 95), V=min(253, max(207, rng.gauss(230, 4))),
                bp=BreadParams(L0=rng.gauss(76, 2.0), L_inf=rng.gauss(26, 1.5), water=0.16 * rng.uniform(0.8, 1.25)),
                rate_mult=rng.uniform(0.8, 1.25))


def make_sim(c, seed):
    return ToasterSim(bp=c["bp"], V=c["V"], Tb0=c["Tb0"], rate_mult=c["rate_mult"], seed=seed)


# break-in: the carry-over learner starts from a guess and learns on real toasts
rng = random.Random(42)
ctl = Controller(target_L=TARGET)
ctl.carry.tau_c = 20.0
learn = []
for i in range(25):
    c = random_conditions(rng)
    out = run_toast("predictive", make_sim(c, 1000 + i), TARGET, controller=ctl)
    learn.append((i + 1, out["final_L"] - TARGET, out["tau_c"]))
TAU_LEARNED = ctl.carry.tau_c
BIAS_LEARNED = ctl.carry.bias

# nominal trace
nom = run_toast("predictive", ToasterSim(seed=7), TARGET, controller=ctl, trace=True)
nom_timer = run_toast("timer", ToasterSim(seed=7), TARGET, timer_s=T_TIMER, trace=True)
cut_ev = [e for e in nom["log"] if e["event"] == "cut"][0]

fig, axs = plt.subplots(2, 1, figsize=(6.8, 5.0), sharex=True, gridspec_kw=dict(height_ratios=[1, 1.25]))
tr = nom["trace"]
ax = axs[0]
ax.plot(tr["t"], tr["Ts"], color=TOAST, lw=2, label="bread surface")
ax.plot(tr["t"], tr["Tair"], color=RED, lw=1.2, alpha=0.8, label="air near the elements")
ax.plot(tr["t"], tr["tc"], color=INK, lw=1, ls="--", label="thermocouple (slot end)")
ax.plot(tr["t"], tr["Tb"], color=GREY, lw=1.2, label="slot structure")
ax.axhspan(155, 190, color=TOAST, alpha=0.08)
ax.text(100, 160, "Maillard zone", fontsize=7.5, color=TOAST)
ax.set_ylim(0, 245)
ax.axvline(nom["t_cut"], color=TEAL, lw=1)
ax.set_ylabel("°C")
ax.legend(ncol=2, fontsize=7.8, loc="upper left")
ax.set_title("One toast, cold toaster, closed loop (simulation)", loc="left")
ax = axs[1]
ax.plot(tr["t"], tr["L"], color=TOAST, lw=2.2, label="true surface L*")
lm = nom["trace"]["Lm"]
ax.scatter([a for a, b in lm], [b for a, b in lm], s=5, color=GREY, alpha=0.6, label="camera L* (noisy)", zorder=1)
lh = nom["trace"]["Lh"]
ax.plot([a for a, b in lh], [b for a, b in lh], color=TEAL, lw=1.4, label="Kalman estimate")
ax.axhline(TARGET, color=INK, lw=0.9, ls="--")
ax.text(186, TARGET - 2.4, f"target L* {TARGET:.0f}", fontsize=8, ha="right")
ax.axvline(nom["t_cut"], color=TEAL, lw=1)
ax.text(nom["t_cut"] - 2, 74, f"cut at {nom['t_cut']:.0f} s\n(predicted final\n{cut_ev['predicted']:.1f})",
        fontsize=7.5, color=TEAL, ha="right", va="top")
ax.text(nom["t_cut"] + 3, TARGET + 6, "pop: browning\nstops in seconds", fontsize=7.5, color=GREY)
ax.set_ylabel("lightness L*")
ax.set_xlabel("time (s)")
ax.set_ylim(50, 80)
ax.legend(fontsize=7.8, loc="lower left", ncol=3)
save(fig, "sim_timeline.svg")


def back_to_back(strategy, n=5, gap_s=20.0, seed=5):
    Tb = 21.0
    res = []
    c_local = Controller(target_L=TARGET)
    c_local.carry.tau_c = TAU_LEARNED
    c_local.carry.bias = BIAS_LEARNED
    for i in range(n):
        s = ToasterSim(Tb0=Tb, seed=seed + i)
        out = run_toast(strategy, s, TARGET, controller=c_local if strategy == "predictive" else None,
                        timer_s=T_TIMER, after_s=gap_s)
        res.append((Tb, out["final_L"], out["t_cut"]))
        Tb = cool_down(s.Tb, 15.0)
    return res


b2b = {s: back_to_back(s) for s in ("timer", "threshold", "predictive")}
fig, ax = plt.subplots(figsize=(6.6, 2.9))
xs = list(range(1, 6))
for s, c, lab in (("timer", RED, "fixed timer (tuned on a cold toaster)"), ("threshold", TOAST, "camera, stop at target"),
                  ("predictive", TEAL, "camera + Kalman + predictive stop")):
    ax.plot(xs, [b for a, b, _ in b2b[s]], "o-", color=c, lw=2, label=lab)
ax.axhline(TARGET, color=INK, lw=0.9, ls="--")
ax.axhspan(TARGET - 2.3, TARGET + 2.3, color=TEAL, alpha=0.07)
ax.set_xticks(xs)
ax.set_xticklabels([f"#{i}\n{b2b['timer'][i - 1][0]:.0f} °C start" for i in xs], fontsize=8)
ax.set_ylabel("final L* (lower = darker)")
ax.set_title("Five toasts back to back: the warm-toaster problem", loc="left")
ax.legend(fontsize=7.8, loc="lower left")
save(fig, "sim_backtoback.svg")

# Monte Carlo
N = 300
rng = random.Random(2026)
conds = [random_conditions(rng) for _ in range(N)]
errs = {}
for s in ("timer", "threshold", "predictive"):
    e = []
    for i, c in enumerate(conds):
        cl = None
        if s == "predictive":
            cl = Controller(target_L=TARGET)
            cl.carry.tau_c = TAU_LEARNED
            cl.carry.bias = BIAS_LEARNED
            cl.carry.alpha = cl.carry.beta = 0.0     # frozen: judge the law, not the learner
        out = run_toast(s, make_sim(c, 50_000 + i), TARGET, controller=cl, timer_s=T_TIMER)
        e.append(out["final_L"] - TARGET)
    errs[s] = e


def summary(e):
    a = sorted(abs(x) for x in e)
    return dict(mean=r(st.mean(e), 2), sd=r(st.pstdev(e), 2), p95=r(a[int(0.95 * len(a)) - 1], 2),
                within2=round(100 * sum(abs(x) <= 2.3 for x in e) / len(e)), burnt=sum(1 for x in e if x + TARGET < 45))


D["sim"] = dict(target=TARGET, timer_s=r(T_TIMER), tau_learned=r(TAU_LEARNED, 1), bias_learned=r(BIAS_LEARNED, 2), N=N,
                nominal_cut_s=r(nom["t_cut"]), nominal_final=r(nom["final_L"], 2), nominal_energy_Wh=r(nom["energy_Wh"], 1),
                nominal_eur=r(nom["energy_Wh"] / 1000 * price_kwh, 3),
                timer_nominal_final=r(nom_timer["final_L"], 2),
                learn_first=r(learn[0][1], 2), learn_last=r(learn[-1][1], 2),
                **{f"mc_{k}": summary(v) for k, v in errs.items()},
                b2b={k: [r(b, 1) for a, b, _ in v] for k, v in b2b.items()},
                b2b_start={k: [r(a, 0) for a, b, _ in v] for k, v in b2b.items()})
D["energy"]["toast_Wh"] = r(nom["energy_Wh"], 1)
D["energy"]["efficiency_pct"] = r(100 * D["energy"]["E_two_Wh"] / nom["energy_Wh"], 0)

fig, ax = plt.subplots(figsize=(6.6, 3.0))
bins = [x * 0.75 for x in range(-24, 25)]
for s, c, lab in (("timer", RED, "fixed timer"), ("threshold", TOAST, "camera, stop at target"),
                  ("predictive", TEAL, "camera + predictive stop")):
    ax.hist([max(-17.9, min(17.9, x)) for x in errs[s]], bins=bins, color=c, alpha=0.55, label=f"{lab}  (σ = {st.pstdev(errs[s]):.1f})")
ax.axvspan(-2.3, 2.3, color=INK, alpha=0.05)
ax.text(2.8, 150, "grey band: ±2.3 L*,\nabout one just-noticeable\ncolour difference", fontsize=7.5, ha="left")
ax.set_xlabel("final L* minus target (negative = darker than wanted)")
ax.set_ylabel("toasts")
ax.set_title(f"{N} random toasts: warm/cold toaster, ±10 % mains, different breads", loc="left")
ax.legend(fontsize=7.8, loc="upper left")
save(fig, "sim_montecarlo.svg")

fig, ax = plt.subplots(figsize=(6.6, 2.6))
ax.plot([a for a, b, c in learn], [b for a, b, c in learn], "o-", color=TEAL, lw=1.8, label="final L* error")
ax.axhline(0, color=INK, lw=0.8)
ax2 = ax.twinx()
ax2.plot([a for a, b, c in learn], [c for a, b, c in learn], "s--", color=GREY, lw=1.2, ms=4, label="learned carry-over τc (s)")
ax2.set_ylabel("τc (s)", color=GREY)
ax2.grid(False)
ax.set_xlabel("toast number (random conditions)")
ax.set_ylabel("L* error")
ax.set_title("Carry-over learning from a bad first guess (τc = 20 s)", loc="left")
h1, l1 = ax.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, fontsize=7.8, loc="lower right")
save(fig, "sim_learning.svg")

# ---------------------------------------------------------------------------
# 7. dead-man overshoot: what 5 extra seconds of heat do at the end of a toast
# ---------------------------------------------------------------------------
s = ToasterSim(seed=3, meas_sigma=0)
s.set_power(True)
while s.L > TARGET + 1.0:
    s.step(0.05)
L_a = s.L
for _ in range(int(5 / 0.05)):
    s.step(0.05)
D["deadman"] = dict(extra_s=5, dL=r(L_a - s.L, 2))

with open(os.path.join(ROOT, "report", "data.json"), "w") as f:
    json.dump(D, f, indent=1)
print(json.dumps(D, indent=1))
