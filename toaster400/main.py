"""TOASTER-400 main loop (runs on the Raspberry Pi 5 as a systemd service).

  python3 -m toaster400.main --config /etc/toaster400/toaster400.toml

Use it like a normal toaster: the plug is ON while READY, you push the lever,
the plug's power meter sees ~1.4 kW and the AI takes over; it cuts the plug at
the right moment and the toast pops.

Loop at 10 Hz: read the thermocouple, measure both bread faces (2 Hz), poll
the plug, step the controller, send the dead-man heartbeat, draw the eyes,
ping the systemd watchdog. Any exception in the I/O path aborts the toast;
the plug's own timer then switches the toaster off even if this process dies.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import threading
import time
import tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .controller import Controller, State, Tick
from .face import FaceEngine, HdmiFace, Hud
from .max31855 import MAX31855
from .shelly import ShellyPlug
from .vision import BreadMeter, DualCapture


def sd_notify(msg: str) -> None:
    addr = os.environ.get("NOTIFY_SOCKET")
    if not addr:
        return
    if addr[0] == "@":
        addr = "\0" + addr[1:]
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
        s.sendto(msg.encode(), addr)


class Shared:
    def __init__(self):
        self.lock = threading.Lock()
        self.status: dict = {}
        self.requests: list = []
        self.face: tuple = ("sleepy", None)       # (emotion, Hud) for the face thread


def run_face(face: FaceEngine, screen: HdmiFace, shared: Shared, t0: float, fps: float = 30.0) -> None:
    """The face lives in its own thread at 30 fps, so a slow frame or a stuck
    HDMI flip can never delay the control loop (plug heartbeat, stop decision).
    It is decoration: if it fails, the toaster keeps toasting."""
    period = 1.0 / fps
    while True:
        t = time.monotonic()
        with shared.lock:
            emo, hud = shared.face
        try:
            screen.show(face.frame(emo, t - t0, hud))
        except Exception as e:
            print(f"face: {e}", flush=True)
            time.sleep(1.0)
        time.sleep(max(0.0, period - (time.monotonic() - t)))


def make_handler(shared: Shared):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/api/status":
                with shared.lock:
                    return self._send(200, shared.status)
            self._send(404, {"error": "not found"})

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0) or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
            if self.path in ("/api/target", "/api/ack"):
                with shared.lock:
                    shared.requests.append((self.path, data))
                return self._send(202, {"queued": self.path})
            self._send(404, {"error": "not found"})

        def log_message(self, *a):
            pass
    return H


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="/etc/toaster400/toaster400.toml")
    cfg = tomllib.load(open(ap.parse_args().config, "rb"))

    from gpiozero import Button, Buzzer, DigitalOutputDevice

    ctl = Controller(target_L=cfg["target_L"])
    ctl.carry.tau_c = cfg.get("tau_c_initial", 6.0)
    pw = open(cfg["plug"]["password_file"]).read().strip() if cfg["plug"].get("password_file") else None
    plug = ShellyPlug(cfg["plug"]["host"], pw, cfg["plug"]["deadman_s"], cfg["plug"]["heartbeat_s"])
    plug.configure_protection(cfg["plug"]["power_limit_w"])
    plug.heat(False)
    tc = MAX31855(cfg["thermocouple"]["spi_bus"], cfg["thermocouple"]["spi_dev"])
    led = DigitalOutputDevice(cfg["cameras"]["led_gpio"])
    cams, meters = [], []
    for side in ("front", "rear"):
        c = cfg["cameras"]
        cams.append(DualCapture(c[side], led, c["exposure_us"], c["analogue_gain"], tuple(c["colour_gains"]),
                                c["lens_dioptres"]))
        r = cfg["roi"]
        meters.append(BreadMeter([tuple(b) for b in r[f"{side}_bread"]], tuple(r[f"{side}_ref"]),
                                 tuple(r["ref_albedo"]), empty_L=r.get(f"{side}_empty_L")))
    face = FaceEngine()
    screen = HdmiFace(cfg["display"].get("rotate", 0)) if cfg["display"]["enabled"] else None
    buzzer = Buzzer(cfg["buttons"]["buzzer_gpio"])
    shared = Shared()
    # orange button cycles the doneness (light / medium / dark), black button = acknowledge
    levels = cfg.get("levels", {"light": 68.0, "medium": 62.0, "dark": 55.0})
    names = list(levels)
    cur = {"i": names.index("medium") if "medium" in names else 0}

    def next_level():
        cur["i"] = (cur["i"] + 1) % len(names)
        shared.requests.append(("/api/target", {"target": levels[names[cur["i"]]]}))
    Button(cfg["buttons"]["level_gpio"]).when_pressed = next_level
    Button(cfg["buttons"]["ack_gpio"]).when_pressed = lambda: shared.requests.append(("/api/ack", {}))
    srv = ThreadingHTTPServer((cfg["web"]["bind"], cfg["web"]["port"]), make_handler(shared))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    sd_notify("READY=1")
    plug_fail, last_vis, last_plug = 0, 0.0, 0.0
    L = rgb = present = frame_t = None
    p_w = p_on = None
    prev_state = ctl.state
    t0 = time.monotonic()
    if screen:
        threading.Thread(target=run_face, args=(face, screen, shared, t0), daemon=True).start()
    while True:
        t = time.monotonic()
        with shared.lock:
            reqs, shared.requests = shared.requests, []
        for path, data in reqs:
            face.poke(t)
            if path == "/api/target" and "target" in data:
                ctl.set_target(float(data["target"]))
            elif path == "/api/ack":
                ctl.acknowledge(t)
        rd = tc.read()
        if t - last_vis >= 0.5:
            last_vis = t
            try:
                ms = [m.measure(*c.pair()[:2]) for c, m in zip(cams, meters)]
                good = [m for m in ms if m.ok]
                L = sum(m.L for m in good) / len(good) if good else None
                rgb = good[0].rgb if good else None
                present = any(m.present for m in good) if good and good[0].present is not None else None
                frame_t = t if good else frame_t
            except Exception as e:                       # camera died: can't see, won't toast
                ctl.external_fault(t, f"camera error: {e}")
        if t - last_plug >= 1.0:
            last_plug = t
            try:
                ps = plug.status()
                p_w, p_on = ps.power_w, ps.on
            except Exception:
                p_w = p_on = None
        power = ctl.step(Tick(t, rd.tc_c, rd.fault, L, frame_t, present, p_w, p_on))
        try:
            plug.heat(power)
            plug_fail = 0
        except Exception as e:
            plug_fail += 1
            if plug_fail >= 3:
                ctl.external_fault(t, f"plug unreachable: {e}")
        if ctl.state != prev_state:
            face.poke(t)
            if ctl.state in (State.DONE, State.ABORT):
                buzzer.beep(0.08, 0.08, n=3 if ctl.state is State.DONE else 10)
            prev_state = ctl.state
        # face (drawn by its own thread) + status
        secs_left = ctl.secs_left
        emo = face.emotion_for(ctl.state.value, t, secs_left, None, bool(present))
        hud = Hud(ctl.state.value, ctl.last_L, ctl.target_L, secs_left, rd.tc_c, rgb, ctl.reason)
        with shared.lock:
            shared.face = (emo, hud)
            shared.status = {"state": ctl.state.value, "reason": ctl.reason, "L": ctl.last_L, "target": ctl.target_L,
                             "secs_left": secs_left, "tc_c": rd.tc_c, "plug_w": p_w, "tau_c": ctl.carry.tau_c,
                             "emotion": emo, "log": ctl.log[-20:]}
        sd_notify("WATCHDOG=1")
        time.sleep(max(0.0, 0.1 - (time.monotonic() - t)))


if __name__ == "__main__":
    main()
