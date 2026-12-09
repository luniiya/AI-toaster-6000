# AI-toaster-6000 (TOASTER-400 build)

A pop-up toaster that **watches its bread** and stops at exactly the shade you want.

- **Sees** the bread through the glass windows of a windowed quartz toaster, with two Camera Module 3 Wide and LED-on/LED-off differencing (the orange element glow cancels out).
- **Thinks** with a Kalman filter on CIE L\* lightness and a predictive stop law that learns the toaster's carry-over.
- **Acts** through a Shelly Plug S Gen3: cutting power releases the toaster's latch, so the toast pops. Every ON command carries a 5 s `toggle_after` dead-man timer that runs on the plug itself.
- **Feels**: two 1.5" RGB OLED eyes (true black background); the iris is the bread colour the camera measures.

| folder | what |
|---|---|
| `toaster400/` | Raspberry Pi 5 software (controller, estimator, vision, face, plug, thermocouple) |
| `analysis/` | engineering calcs + toaster physics simulator driving the real controller |
| `blender/` | procedural Blender (bpy) model and renders |
| `report/` | Typst design report, figures, renders |

Work in progress: the report and tests are landing in the next commits.
