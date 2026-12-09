# AI-toaster-6000

*code name TOASTER-400, for its 400 IQ*

A pop-up toaster that **watches its bread** and pops at exactly the shade you want, with a big AMOLED face (white, Cozmo-style eyes) that shows how it feels about it.

![AI-toaster-6000](report/renders/hero.png)

![the face: sleepy, curious, focused while toasting, excited, happy, worried, alarm](docs/face_demo.gif)

*The face, straight out of `toaster400/face.py` (`python3 analysis/face_demo.py`). On the panel the eyes are also interlaced like Cozmo's, against burn-in.*

**[Design report (PDF)](report/AI-toaster-6000-report.pdf)**: physics, the H100 question, trade studies, vision, control, safety, buying guide (≈ 830 €), assembly tutorial, test plan.

## How it works

| | |
|---|---|
| **Sees** | Two Camera Module 3 Wide look through the glass sides of a windowed quartz toaster. Each measurement is an LED-on / LED-off frame pair: subtracting them cancels the orange element glow; a white reference chip turns it into reflectance, then CIE L\* (the food-science measure of browning). |
| **Thinks** | A Kalman filter tracks L\* and its slope. The stop law cuts power early by the browning expected after the cut (carry-over τc) and learns τc plus a run-to-run bias after every toast. |
| **Acts** | A Shelly Plug S Gen3 feeds the toaster. Cutting it releases the toaster's latch magnet, so the toast pops. Every ON command carries `toggle_after=5`: a dead-man timer that runs on the plug, so a crashed Pi or dead Wi-Fi still ends with the toaster off. |
| **Feels** | One 6.67" flexible AMOLED (DFRobot DFR1262, 2400x1080, HDMI) with white blocky eyes on true black, Cozmo / EMO style: sleepy, curious, focused, excited, happy, worried, alarm. Cozmo's interlace trick against burn-in. A dim strip shows L\*, time left and the measured bread colour while toasting. |

You use it like a normal toaster: bread in, lever down. The plug's power meter sees the elements switch on and the AI takes over.

## Results (simulation, software in the loop)

The controller in `toaster400/` runs against a physics model of a quartz toaster (`analysis/toastsim.py`). 300 random toasts (cold or hot toaster, 207 to 253 V mains, different breads):

| strategy | mean error (L\*) | σ | burnt |
|---|---|---|---|
| fixed timer (tuned cold) | −6.75 | 6.53 | 20 |
| camera, stop at target | −1.87 | 0.37 | 0 |
| **camera + predictive stop** | **+0.04** | **0.34** | **0** |

The model is physically motivated but not yet fitted to a real toaster: the test plan in the report is how the real numbers get measured.

## Repo map

| path | what |
|---|---|
| `toaster400/controller.py` | state machine (READY / TOASTING / DONE / ABORT) and interlocks |
| `toaster400/estimator.py` | Kalman filter, predictive stop law, carry-over + bias learning |
| `toaster400/vision.py` | LED differencing, reference chip, sRGB → CIELAB, Picamera2 capture |
| `toaster400/face.py` | the face: shape-only moods with tweening, HUD strip, interlace + drift burn-in hygiene, pygame/KMS HDMI output |
| `toaster400/shelly.py` | plug client with the dead-man heartbeat |
| `toaster400/max31855.py` | thermocouple reader with fault decoding |
| `toaster400/main.py` | the 10 Hz loop, web API, buttons, systemd watchdog |
| `analysis/` | engineering calcs, toaster model, Monte Carlo, figures → `report/data.json` |
| `blender/render.py` | procedural Blender scene (bpy) and every render in the report |
| `report/report.typ` | the Typst report (numbers pulled from `data.json`) |
| `deploy/` | systemd unit, config, nftables (single-IP rules), OpenWrt IoT rules, Pi `config.txt` |
| `tests/` | 44 tests: datasheet frames, estimator, interlocks, differencing, face, closed loop |

## Build everything

```sh
pip install bpy typst numpy pillow matplotlib pytest   # bpy = Blender as a Python module
make test        # 41 tests
make analysis    # calcs + simulation + figures
make preview     # quick low-res renders (~1 min)
make renders     # final renders (~20 min on 2 cores)
make report      # report/AI-toaster-6000-report.pdf
```

## Safety

Never leave it toasting unattended. Don't modify the toaster's mains wiring; this design doesn't need you to. Keep the Pi's power supply on a different socket than the smart plug. Run the test plan (T1 to T14) before trusting it.
