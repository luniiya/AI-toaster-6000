"""Software in the loop: the real controller against the toaster model."""
from toastsim import ToasterSim, run_toast

from toaster400.controller import Controller


def test_closed_loop_hits_target_cold_and_warm():
    for Tb0 in (21.0, 90.0):
        c = Controller(target_L=62.0)
        c.carry.tau_c = 6.0
        out = run_toast("predictive", ToasterSim(Tb0=Tb0, seed=3), 62.0, controller=c)
        assert not out["aborted"]
        assert abs(out["final_L"] - 62.0) < 2.3


def test_timer_drifts_on_a_warm_toaster():
    cold = run_toast("timer", ToasterSim(Tb0=21.0, seed=1), 62.0, timer_s=154.0)["final_L"]
    warm = run_toast("timer", ToasterSim(Tb0=90.0, seed=1), 62.0, timer_s=154.0)["final_L"]
    assert warm < cold - 5.0
