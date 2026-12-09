// TOASTER-400 design report. Build: make report (or typst compile --root . report/report.typ)
#let d = json("data.json")
#let anchors = json("renders/anchors.json")

#let toast = rgb("#C8781E")
#let teal = rgb("#1F7A8C")
#let ink = rgb("#1d1d1f")
#let mute = rgb("#6b6b70")
#let soft = rgb("#f5f2ed")
#let red = rgb("#C0392B")

#let f(x, n: 1) = str(calc.round(float(x), digits: n))
#let ls = $L^*$

#set document(title: "AI-TOASTER-6000: an engineered AI toaster", author: "luniiya + Claude")
#set page(paper: "a4", margin: (x: 2.0cm, top: 2.1cm, bottom: 2.1cm),
  header: context {
    if counter(page).get().first() > 1 [
      #set text(8pt, fill: mute)
      AI-TOASTER-6000 #h(1fr) design report v1.0, December 2026
      #v(-4pt) #line(length: 100%, stroke: 0.4pt + rgb("#dddad4"))
    ]
  },
  footer: context {
    if counter(page).get().first() > 1 [
      #set text(8pt, fill: mute)
      #link("https://github.com/luniiya/AI-toaster-6000")[github.com/luniiya/AI-toaster-6000] #h(1fr) #counter(page).display()
    ]
  })
#set text(font: "Source Sans 3", size: 10.4pt, lang: "en", fill: ink)
#set par(justify: true, leading: 0.6em, spacing: 0.95em)
#set heading(numbering: "1.1")
#show heading: set text(font: "Inter Display", weight: "semibold")
#show heading.where(level: 1): it => {
  pagebreak(weak: true)
  v(0.3cm)
  block(below: 0.7em)[
    #set text(22pt)
    #if it.numbering != none [#text(fill: toast)[#counter(heading).display()] #h(0.3em)]#it.body
  ]
}
#show heading.where(level: 2): set text(13.5pt)
#show heading.where(level: 3): set text(11.5pt)
#show raw: set text(font: "DejaVu Sans Mono", size: 8.4pt)
#show raw.where(block: true): block.with(fill: soft, inset: 8pt, radius: 4pt, width: 100%)
#show figure.caption: set text(9pt, fill: mute)
#show link: set text(fill: teal)
#set table(stroke: 0.5pt + rgb("#d9d5cf"), inset: 5.5pt)
#show table.cell.where(y: 0): set text(weight: "semibold")
#show table: set text(9.2pt)
#show table: set par(justify: false)
#show table: it => block(breakable: false, it)

#let note(title, body, color: teal) = block(fill: color.lighten(92%), stroke: (left: 2.5pt + color),
  inset: (x: 10pt, y: 8pt), radius: (right: 4pt), width: 100%)[
  #set par(justify: false)
  #text(weight: "semibold", fill: color)[#title] \ #body]
#let kpi(big, small) = box(width: 100%, inset: 8pt, radius: 4pt, fill: soft)[
  #set par(justify: false)
  #text(17pt, weight: "bold", fill: toast, font: "Inter Display")[#big] \ #text(8.5pt, fill: mute)[#small]]

// labels on top of a render: anchors are fractions of the image, (0,0) top-left
#let labelled(path, keys, w: 100%, aspect: 0.625, dot: toast) = layout(size => {
  let W = if type(w) == ratio { size.width * w } else { w }
  let H = W * aspect
  box(width: W, height: H, {
    image(path, width: W)
    for (k, xy) in keys {
      place(top + left, dx: xy.at(0) * W - 7pt, dy: xy.at(1) * H - 7pt,
        circle(radius: 7pt, fill: dot, stroke: 1pt + white,
          align(center + horizon, text(7.5pt, weight: "bold", fill: white, font: "Inter")[#k])))
    }
  })
})

// ============================================================================ cover
#page(margin: (x: 0cm, top: 0cm, bottom: 0cm), header: none, footer: none)[
  #image("renders/hero.png", width: 100%)
  #pad(x: 2cm, top: 0.6cm)[
    #text(10pt, fill: toast, weight: "semibold", font: "Inter")[DESIGN REPORT · BUYING GUIDE · ASSEMBLY TUTORIAL]
    #v(0.1cm)
    #text(40pt, weight: "bold", font: "Inter Display")[AI-TOASTER-6000]
    #v(-0.35cm)
    #text(15pt, fill: mute, font: "Inter Display")[An engineered AI toaster that watches its bread, \ stops at exactly your shade, and has feelings about it.]
    #v(0.5cm)
    #grid(columns: (1fr, 1fr, 1fr, 1fr), gutter: 8pt,
      kpi[σ #f(d.sim.mc_predictive.sd, n: 2)][#ls error over #d.sim.N simulated toasts (fixed timer: σ #f(d.sim.mc_timer.sd))],
      kpi[#d.elec.deadman_s s][worst case to power-off if the brain dies (dead-man runs on the plug)],
      kpi[0 wires][mains wiring done by you: the appliance is not opened],
      kpi[#f(d.h100.rate_ratio_190_vs_85, n: 0)×][slower browning at H100 die temperature than in a toaster],
    )
    #v(0.5cm)
    #text(9pt, fill: mute)[v1.0 · December 2026 · Toulouse · code name TOASTER-400 (for its 400 IQ) · code, Blender scene and simulation: #link("https://github.com/luniiya/AI-toaster-6000")[github.com/luniiya/AI-toaster-6000]]
  ]
]

#outline(depth: 2, indent: 1.2em)

// ============================================================================ 1
= Summary

AI-TOASTER-6000 (code name TOASTER-400, for its 400 IQ) is a kit around a store-bought *windowed pop-up toaster*. Two cameras look through the toaster's glass windows at both faces of the bread, a Raspberry Pi 5 turns what they see into a lightness number #ls (the food-science standard for browning), predicts when the toast will hit your target, and cuts the power at the right moment through a smart plug. Cutting power releases the toaster's latch magnet, so *the toast pops*: the AI stops the toast exactly the way the toaster's own timer would, just at a smarter time. A wide AMOLED on a visor in front of the toaster shows two white, Cozmo-style eyes: what it is doing and how it feels about it.

#grid(columns: (1fr, 1fr, 1fr, 1fr), gutter: 7pt,
  note[Sees][2 × Camera Module 3 Wide through the windows. LED on/off frame differencing removes the orange quartz glow.],
  note[Thinks][Kalman filter on #ls, predictive stop law, learns the carry-over and its own bias toast after toast.],
  note[Acts][Shelly Plug S Gen3. Every ON carries a #d.elec.deadman_s s `toggle_after` timer that runs *on the plug*.],
  note[Feels][One 6.67" AMOLED: white Cozmo-style eyes on true black, plus a dim strip with #ls, time left and the bread colour it measures.],
)

== Key decisions (and why)

#table(columns: (auto, 1fr, 1.25fr),
  [Decision], [Choice], [Why],
  [Platform], [Windowed pop-up toaster (quartz elements, glass sides)], [A normal toaster hides the bread behind glowing wire grids. Windowed toasters exist because quartz elements move out of the way (§5).],
  [Actuator], [Certified smart plug, no mains wiring], [Power cut = pop, for free. Zero work inside a 230 V appliance. Its meter also detects the lever push and a welded relay.],
  [Fail-safe], [Dead-man timer on the plug + toaster's own timer], [If the Pi, the Wi-Fi or the code dies, the toaster still switches off within #d.elec.deadman_s s, with no software involved.],
  [Sensing], [Colorimetry (#ls) with active illumination], [#ls is how food scientists measure browning, and it tracks acrylamide formation too (§3). Differencing makes it immune to the element glow.],
  [Compute], [Pi 5 CPU only], [The measurement is classical image maths at 2 Hz (< 20 ms). No neural network needed in the loop; AI HAT and GPUs are optional extras (§5.3).],
  [Heat source], [The toaster's own 1450 W quartz elements], [The H100 idea fails on the second law of thermodynamics, not on budget (§4).],
)

== Results so far (simulation) and what is not proven yet

The controller in this report is the actual code in `toaster400/`, run *software-in-the-loop* against a physics model of a quartz toaster (§8). Over #d.sim.N random toasts (cold or hot toaster, mains between 207 and 253 V, different breads) the closed loop lands with a mean error of #f(d.sim.mc_predictive.mean, n: 2) and σ = #f(d.sim.mc_predictive.sd, n: 2) #ls units; #d.sim.mc_predictive.within2 % of toasts are within ±2.3, about one just-noticeable colour difference. A fixed timer tuned on a cold toaster gets σ = #f(d.sim.mc_timer.sd) and #d.sim.mc_timer.burnt burnt toasts.

#note([Honesty box], color: toast)[The toaster model is physically motivated but *not yet fitted to a real toaster*; its parameters are tuned so a cold 1450 W toaster makes golden toast in about 2.5 minutes. Treat the simulation as a design tool that proves the control logic and the failure handling, not as a measured result. The test plan (§12) is how the real numbers get measured, and the Pi logs everything needed to refit the model.]

// ============================================================================ 2
= Requirements

#table(columns: (auto, 1fr, auto, auto),
  [ID], [Requirement], [Target], [Verified by],
  [R1], [Final toast lightness matches the chosen target, cold or warm toaster], [±2.3 #ls], [T9, T10],
  [R2], [Any single failure (software, Wi-Fi, sensor, camera) ends with the toaster off], [≤ 6 s], [T4, T2, unit tests],
  [R3], [No modification of mains wiring by the builder], [0 mains joints], [design],
  [R4], [Behaves like a normal toaster: put bread in, push the lever], [no extra step], [T5],
  [R5], [Camera and electronics stay within their temperature ratings], [camera < 45 °C], [T3],
  [R6], [Shows state, time left and an emotion; the AMOLED must not burn in], [interlace, motion, sleep after 2 min], [T14],
  [R7], [Works offline, no cloud; only your devices can talk to it], [single-IP rules], [T13],
  [R8], [Relay life of at least 5 years at 2 toasts a day], [≤ 2 switchings/toast], [design, §10.3],
  [R9], [Detects burning and flames and stops], [abort + pop < 1 s], [T11],
  [R10], [Budget], [< 850 € (was 700 € before the big face)], [§11],
)

// ============================================================================ 3
= The physics of toast

== Two stages: dry, then brown

Toasting happens in two stages: first the surface dries, then it browns through the Maillard reaction. A patent on toaster control states it plainly and adds the problem this whole project solves: a toaster tuned to brown bread from room temperature gives much browner or burnt toast when it starts warm from a previous cycle (#link("https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11234559")[US 11234559]). While the surface is wet it is clamped near 100 °C by evaporation; only once it dries can it climb into the browning range. Maillard browning becomes significant above roughly 140 to 155 °C, and toast is done when its surface sits between about 155 and 190 °C depending on the shade (#link("https://en.wikipedia.org/wiki/Toast_(food)")[Wikipedia, Toast]).

== Measuring "how toasted": #ls

Food science measures browning with the CIE #ls lightness coordinate (0 = black, 100 = white). Lightness of bakery surfaces follows *first-order kinetics* toward an end value, with an Arrhenius temperature dependence; for pastry the activation energy is about 66 kJ/mol (#link("https://mro.massey.ac.nz/handle/10179/5549")[Massey University thesis]):

$ (d L^*)/(d t) = -k(T_s) (L^* - L^*_infinity), quad k(T) = k_150 exp(-E_a/R (1/T - 1/(423 "K"))) $

#ls also works as a health dial: when bread is toasted at 180 °C, browning (Δ#ls) correlates linearly with HMF and acrylamide (#link("https://research.wur.nl/en/publications/characterization-of-the-maillard-reaction-in-bread-crisps/")[Capuano et al.]), and the UK Food Standards Agency advises aiming for golden yellow or lighter when toasting (#link("https://www.gov.uk/government/publications/acrylamide/acrylamide")[FSA]). The default target, #ls = #f(d.sim.target, n: 0), is that golden.

== Energy: where 1450 W goes

#table(columns: (1fr, auto),
  [Per slice (30 g, assumed), heat crumb +70 K at 2.7 J/(g·K)], [#d.energy.E_sens_kJ kJ],
  [Evaporate ≈3 g of water (2257 J/g)], [#d.energy.E_evap_kJ kJ],
  [Heat a 3 g crust layer to browning temperature], [#d.energy.E_crust_kJ kJ],
  [*Two slices, ideal*], [*#d.energy.E_two_kJ kJ = #d.energy.E_two_Wh Wh*],
  [Electrical energy of one simulated toast at 1450 W], [#d.energy.toast_Wh Wh],
)
About #d.energy.efficiency_pct % of the electricity ends up in the bread; the rest heats reflectors, glass and air. That is normal for toasters, and it is the *temperature* of the heat that matters, not the quantity, which brings us to the H100.

// ============================================================================ 4
= The H100 question

The original idea: put an NVIDIA H100 inside, let it think, and toast the bread with its waste heat. The H100 SXM is rated up to #d.h100.tdp_sxm_w W and the PCIe card 300 to #d.h100.tdp_pcie_w W (#link("https://www.colfax-intl.com/nvidia/nvidia-h100")[Colfax H100 specs]), which is the same order as a toaster. Plenty of heat. Wrong temperature.

#figure(image("renders/h100.png", width: 92%),
  caption: [The "inference toaster" concept, rendered: a passive accelerator card with a printed duct onto a slice of bread. The slice stays pale.])

== The second law says no

Heat only flows from hot to cold. The hottest point in the GPU's heat path is the die, and data-center GPUs throttle and shut down to protect it: `nvidia-smi` on an NVIDIA data-center GPU reports #d.h100.t_maxop_c °C max operating, #d.h100.t_slow_c °C slowdown and #d.h100.t_shut_c °C shutdown (#link("https://forums.developer.nvidia.com/t/power-consumption-of-gpus-does-not-go-above-100w-nvidia-smi/256737")[NVIDIA forums]). Whatever you duct toward the bread is colder than that, while browning needs a surface well above 140 °C. Worse, below 100 °C the surface never even finishes drying, so the Maillard stage never really starts.

#figure(image("figures/h100_kinetics.svg", width: 100%),
  caption: [Time to golden at a constant surface temperature, from the first-order #ls model (extrapolated below about 120 °C, so read the left part as orders of magnitude). At 85 °C the same browning takes about #f(d.h100.t_gold_80c_h, n: 0) hours; the rate is #f(d.h100.rate_ratio_190_vs_85, n: 0) times slower than at 190 °C.])

== Could a heat pump save it?

In principle yes: a high-temperature heat pump can lift waste heat. A simulated cycle reaches an overall COP of 1.9 for 150 °C steam from 50 °C waste heat (#link("https://infoscience.epfl.ch/entities/publication/549840d0-5ed2-4d0b-92d1-584e8ed2faaa")[EPFL / SINTEF]). With the H100's #d.h100.tdp_sxm_w W as the source:

$ Q_"hot" = Q_"GPU" "COP"/("COP" - 1) = #d.h100.tdp_sxm_w dot 1.9/0.9 approx #d.h100.hp_Q_hot_w "W", quad W_"compressor" = Q_"hot" - Q_"GPU" approx #d.h100.hp_W_comp_w "W" $

#figure(image("figures/heatpump.svg", width: 90%),
  caption: [You can't stack temperatures: two 80 °C sources are still 80 °C, and insulating the GPU only makes it throttle. A heat pump can lift heat from cold to hot because you pay for it with compressor work (Clausius: never by itself). Energy balance: $Q_"hot" = Q_"GPU" + W$.])

So you would add a #d.h100.hp_W_comp_w W compressor to reach 150 °C, the very bottom of the browning range, where golden takes #f(d.h100.t_gold_150c_min) minutes. Even a perfect (Carnot) machine could not beat a COP of #d.h100.carnot_cop for this lift. A 20 € quartz element does it in two minutes.

#table(columns: (1fr, auto, auto),
  [], [H100 heat (direct)], [quartz element],
  [Source temperature], [≤ #d.h100.t_shut_c °C], [≈900 °C (glowing)],
  [Carnot factor vs 20 °C (how useful the heat is)], [#d.h100.carnot_gpu], [#d.h100.carnot_elem],
  [Golden toast], [never (~#f(d.h100.t_gold_80c_h, n: 0) h, extrapolated)], [≈2.5 min],
  [Hardware cost], [≈31 000 USD per card (#link("https://www.cloudzero.com/blog/h100-gpu-cost/")[CloudZero, Q4 2026])], [inside a ≈220 € toaster],
  [Electricity, 5 min], [#d.h100.kwh_5min kWh = #f(d.h100.eur_5min, n: 3) €], [about the same],
)

#note[Verdict][Use GPUs for the *brain*, never for the heat. The bread-browning maths runs fine on the Pi's CPU. If you want a big model for fun (§13), run it on a machine you already own and keep it out of the safety loop.]

// ============================================================================ 5
= Concept and trade studies

== Platform: how do we see the bread?

#table(columns: (1fr, 1.6fr, auto),
  [Option], [Assessment], [Verdict],
  [Normal slot toaster], [Bread sits 1 cm from red-hot nichrome grids that block every line of sight. No camera can see the faces.], [✗],
  [Slot toaster + optical probe], [A fibre looking at one spot, inside the radiant beam, through a hole you drill. One spot, hard to calibrate, invasive.], [✗],
  [Toaster oven (first draft)], [Perfect view through the door; but after power-off the cavity keeps browning (≈20 s carry-over) and, as the client noted, it is an oven, not a toaster.], [✗],
  [*Windowed pop-up toaster*], [Uses tubular quartz elements instead of wire grids precisely so you can see in (#link("https://www.rtings.com/toaster/reviews/dash/clear-view-long-slot")[RTINGS]). Both faces visible through glass, the toast leaves the heat when it pops.], [*✓*],
)

The reference choice for France is the Magimix Vision: a French design with double-wall borosilicate glass, an XL 260 × 41 mm slot, 8 browning levels and four quartz elements (#link("https://www.digitec.ch/en/s1/product/magimix-vision-toasters-5656034")[digitec]), 1450 W (#link("https://currys.co.uk/products/magimix-vision-2slice-toaster-silver-10291380.html")[Currys]), about 219 € (#link("https://coolblue.be/en/product/601179/magimix-le-vision-toaster-matte-chrome.html")[Coolblue]). Reviews note its quartz elements sit at the base and glow like a small bar fire (#link("https://www.trustedreviews.com/reviews/magimix-vision-toaster")[Trusted Reviews]), and on other windowed toasters the orange glow makes judging the toast by eye unreliable (#link("https://www.tomsguide.com/home/home-appliances/dash-clear-view-toaster-review")[Tom's Guide]). That glow is the main vision problem, solved in §7.2.

== Actuation: how do we stop it?

#table(columns: (1fr, 1.6fr, auto),
  [Option], [Assessment], [Verdict],
  [SSR inside the toaster], [What toaster-oven reflow conversions do: per-element control, no wear. But mains wiring inside the appliance, and counterfeit SSRs are common (#link("https://protosupplies.com/inferior-counterfeit-fotek-ssr-25-solid-state-relays-on-the-market/")[ProtoSupplies]).], [phase 2],
  [Home-made relay box], [Keeps the appliance closed (#link("https://www.digikey.com/es/maker/projects/how-to-build-a-solder-reflow-oven/6c52df4782084f8d97c62d1349df058f")[DigiKey maker]), but you build and certify a 230 V box yourself.], [✗],
  [*Certified smart plug*], [Shelly Plug S Gen3: 12 A, 2500 W resistive, power metering, overheating and over-power protection, local RPC API (#link("https://www.shelly.com/products/shelly-plug-s-gen3-1")[Shelly]). Cutting it pops the toast.], [*✓*],
)

The plug's `Switch.Set` call accepts `toggle_after`: the device flips the output back by itself after that many seconds (#link("https://shelly-api-docs.shelly.cloud/gen2/ComponentsAndServices/Switch")[Shelly API]), and because that timer runs on the device, the switch also turns off when the controller or the Wi-Fi is down (#link("https://www.home-assistant.io/actions/shelly.command/")[Home Assistant docs]). The controller sends every ON with `toggle_after = 5` and repeats it every second while it wants power: a hardware dead-man switch.

== Compute: what thinks?

#table(columns: (1fr, 1.6fr, auto),
  [Option], [Assessment], [Verdict],
  [*Pi 5, CPU only*], [Two #ls measurements per second are medians and colour-space maths on a few ROIs: well under 20 ms. Even a nano YOLO segmentation model runs at ≈67 ms per image on the Pi 5 CPU with NCNN (#link("https://www.ultralytics.com/blog/raspberry-pi-object-detection")[Ultralytics]).], [*✓*],
  [Pi 5 + AI HAT+ 2], [40 TOPS Hailo-10H with 8 GB (#link("https://www.raspberrypi.com/products/ai-hat-plus-2/")[Raspberry Pi]); launched at 130 USD, now listed at 200 USD (#link("https://pip-assets.raspberrypi.com/categories/1319-raspberry-pi-ai-hat-2/documents/RP-009655-MM-6-raspberry-pi-ai-hat-plus-2-product-brief.pdf")[product brief]). Nothing in the loop needs it.], [optional],
  [GPU server on the LAN], [A vision-language model on your own GPU box could add "make it like yesterday". Fine as an advisor over the network, never in the stop decision.], [phase 2],
  [H100], [See §4.], [✗],
)

== Sensing: what do we measure?

#table(columns: (1fr, 1.6fr, auto),
  [Sensor], [Assessment], [Verdict],
  [*Colour cameras through the glass*], [Whole faces, both sides, spatial median, presence and burn detection.], [*✓*],
  [Thermal camera through the glass], [Glass is opaque in the long-wave infrared: it would measure the window, not the bread.], [✗],
  [*K thermocouple at the slot end*], [Exhaust air: a flame / over-temperature interlock, not a control input.], [*✓ safety*],
  [*Plug power meter*], [Free: detects the lever push, the toaster stopping itself, and a welded relay.], [*✓*],
)

// ============================================================================ 6
= System design

#figure(labelled("renders/hero.png", anchors.at("hero", default: (:)), aspect: 0.625),
  caption: [The build. A: windowed toaster on the base plate. B: AMOLED face. C: front camera, behind the face plate, looking at the window. D: base plate. E: electronics pod. F: smart plug. G: slot-end thermocouple. A rear camera (not visible) looks through the back window.])

== Architecture

#grid(columns: (1fr, auto, 1.15fr, auto, 1fr), gutter: 5pt, align: horizon,
  block(fill: soft, inset: 8pt, radius: 4pt, width: 100%)[
    *Sensors* \
    #text(9pt)[front + rear camera (CSI) \ LED bars (GPIO16 → MOSFET) \ thermocouple (SPI0) \ 2 × DS18B20 (1-Wire) \ plug power meter (Wi-Fi) \ 2 buttons]],
  text(16pt, fill: toast)[→],
  block(fill: toast.lighten(88%), inset: 8pt, radius: 4pt, width: 100%)[
    *Raspberry Pi 5* \
    #text(9pt)[`vision.py` LED differencing → #ls \ `estimator.py` Kalman + stop law \ `controller.py` states + interlocks \ `face.py` eyes + HUD (own 30 fps thread) \ `shelly.py` dead-man heartbeat \ systemd watchdog 5 s]],
  text(16pt, fill: toast)[→],
  block(fill: soft, inset: 8pt, radius: 4pt, width: 100%)[
    *Actuators / outputs* \
    #text(9pt)[Shelly plug → toaster \ (power cut = pop) \ 6.67" AMOLED face (HDMI) \ buzzer \ JSON web API (LAN, port 8400)]],
)

== States

#table(columns: (auto, auto, 1fr, 1fr),
  [State], [Plug], [Enters when], [Leaves when],
  [READY], [ON], [boot, toast removed, acknowledged], [plug sees > 600 W for 0.5 s (lever pushed) → TOASTING],
  [TOASTING], [ON], [lever detected], [predicted final #ls reaches target → DONE; any interlock → ABORT; toaster stops itself → DONE],
  [DONE], [OFF], [cut (toast pops)], [toast removed (vision) or 90 s → READY; learns carry-over + bias],
  [ABORT], [OFF], [any interlock or I/O fault], [a human presses the black button (latched)],
)

== Pin map (Raspberry Pi 5)

#table(columns: (1fr, auto, 1fr),
  [Signal], [GPIO (pin)], [Goes to],
  [SPI0 SCLK / MISO / CE0], [11 (23) / 9 (21) / 8 (24)], [MAX31855 SCK / DO / CS],
  [LED bars], [16 (36)], [logic-level MOSFET gate (100 Ω series, 100 kΩ pull-down)],
  [1-Wire], [4 (7)], [2 × DS18B20, 4.7 kΩ pull-up to 3V3],
  [Buttons: level, acknowledge], [5 (29), 6 (31)], [to GND, internal pull-ups],
  [Buzzer], [13 (33)], [active 5 V buzzer via NPN or MOSFET],
  [3V3 / 5V / GND], [1, 17 / 2, 4 / 6, 9, 14, 20 ...], [3V3: sensors; 5V: fans + LEDs],
)

The face needs no GPIO at all: micro-HDMI 0 goes to the AMOLED's driver board and one USB-A port powers it (5 V, about 0.6 A; on the official 27 W supply the Pi 5 allows 1.6 A across its USB ports). Both MIPI connectors stay with the cameras, and SPI1 plus GPIO 17, 18, 23, 24 and 25 are free for later.

Power budget (5 V): Pi 5 under load ≈8 W, two cameras ≈0.5 W, the AMOLED ≈3 W typical (black pixels draw nothing and the interlace halves the eyes), LED bars 5 W peak at 50 % duty, two 30 mm fans ≈1 W: about 18 W peak, inside the official 27 W supply. The Pi's supply goes into an *ordinary* socket, never through the smart plug, or the brain would switch itself off.

// ============================================================================ 7
= Vision: measuring toast through a window

== The visor

The front camera sits in the middle of the visor, right behind the face, #d.optics.d_bread_mm mm from the bread plane. With the Wide lens (#d.optics.hfov° × #d.optics.vfov° field of view, #link("https://datasheets.raspberrypi.com/camera/sensor-assembly-product-brief.pdf")[Raspberry Pi]) it covers #d.optics.width_cov_mm mm horizontally, so both slices take #f(d.optics.bread_frac * 100, n: 0) % of the frame width: about #d.optics.px_per_mm pixels per millimetre at 1536 × 864, far more than a median needs.

#figure(image("figures/optics_section.svg", width: 84%),
  caption: [Glare geometry. The window reflects a few percent per glass surface, so the LED bar would show up as a bright smear if its mirror image fell inside the bread region. Mounted on the visor's hood, its reflection appears at +#d.optics.glare_outer_deg° while the bread spans #d.optics.bread_bot_deg° to +#d.optics.bread_top_deg°: a #d.optics.glare_margin_deg° margin. Never mount the LEDs below the camera.])

== Cancelling the glow: LED differencing

Quartz elements glow orange and their output changes during the toast, so a plain photo is tinted and drifts. Each measurement is therefore *two* frames at fixed exposure, gain and white balance: LED bars on, then off, about 70 ms apart. With $I$ the linearised pixel value, $rho$ the bread's reflectance and $E$ the light falling on it:

$ I_"on" - I_"off" = rho (E_"LED" + E_"glow" + E_"room") - rho (E_"glow" + E_"room") = rho E_"LED" $

The glow and the room light cancel. A white ceramic reference chip of known albedo $rho_"ref"$ in the corner of the view, lit by the same LED, then gives reflectance without knowing $E_"LED"$: $rho = rho_"ref" (I_"on" - I_"off")_"bread" / (I_"on" - I_"off")_"ref"$. The reflectance goes through sRGB → XYZ → CIELAB (D65), and the median over the inner 60 % of each slice box gives #ls. A unit test renders a synthetic scene with the glow going from cold to hot: the reading moves by less than 1 #ls unit while the raw pixels change a lot.

Auto exposure and auto white balance are *off*: they would "correct away" exactly the browning we want to measure. Focus is locked at 1/0.203 m = 4.9 dioptres.

== Thermal design of the camera

Camera Module 3 is rated 0 to 50 °C (#link("https://www.raspberrypi.com/documentation/accessories/camera-module-3.html")[Raspberry Pi docs]) and sits #d.thermal.gap_mm mm from a hot window. AEG says the glass of its built-in ovens can run up to 65 K above room temperature (#link("https://support.aeg.co.uk/support-articles/article/oven-front-panel-door-gets-hot")[AEG]); a toaster window sits much closer to its elements and may be hotter, so the design is checked up to 160 °C and T3 measures yours. The camera board sees the window with a view factor of #d.thermal.F (parallel-rectangle formula, Appendix A) and is cooled by the air around it:

$ P_"self" + alpha F sigma (T_g^4 - T_c^4) A_"face" = h A_"tot" (T_c - T_"air") $

#figure(image("figures/camera_thermal.svg", width: 92%),
  caption: [Bare, the camera crosses 50 °C once the glass passes about #d.thermal.max_glass_bare °C. A polished aluminium shield with a 14 mm aperture cuts the radiation it receives to #f(d.thermal.ap_frac * 100, n: 0) %; a 30 mm fan (h ≈ 40 W/m²K) holds it near #f(d.thermal.fan_at_150) °C even with 150 °C glass. Assumptions: 0.25 W self-heating, 30 °C air.])

// ============================================================================ 8
= Control: when to pop

== Estimator

The state $x = [L, v]^T$ (lightness and its rate, in #ls per second) follows a constant-velocity Kalman filter with measurement noise $r = 0.7^2$ (from the reference-chip test) and process noise $q = 6 dot 10^(-4)$, which was tuned in the simulator: larger values make the slope estimate jumpy, smaller ones make it lag when browning accelerates.

$ F = mat(1, Delta t; 0, 1), quad Q = q mat(Delta t^3 \/ 3, Delta t^2 \/ 2; Delta t^2 \/ 2, Delta t), quad H = mat(1, 0) $

== Predictive stop law

After the cut the surface is still hot for a few seconds and keeps browning. The controller cuts *before* the target by the browning it expects during that carry-over:

$ hat(L)_"final" = hat(L) + hat(v) tau_c + b <= L_"target" => "cut" $

Two parameters are learned after every toast from what the camera sees after the pop. The carry-over time constant: $tau_c arrow.l (L_"cut" - L_"final") \/ (-v_"cut")$ (exponential moving average). And a run-to-run bias $b arrow.l b + 0.3 (L_"final" - L_"target")$: integral action across toasts, the classic semiconductor-fab trick, which removes the small constant offset that estimator lag leaves. A raw reading already 1.5 past the target stops immediately (backstop).

#figure(image("figures/sim_timeline.svg", width: 100%),
  caption: [One simulated toast from a cold toaster. The surface sits at 100 °C while it dries, then climbs into the Maillard zone and browns. The controller cuts at #f(d.sim.nominal_cut_s, n: 0) s; the toast pops and ends at #ls #f(d.sim.nominal_final, n: 2) for a target of #f(d.sim.target, n: 0).])

== Why a camera beats a timer: the warm toaster

#figure(image("figures/sim_backtoback.svg", width: 96%),
  caption: [Five toasts in a row with 20 s between them. The toaster warms up and a fixed timer tuned on a cold toaster drifts from #ls #d.sim.b2b.timer.at(0) to #d.sim.b2b.timer.at(4), the effect reviewers test for with a second slice straight after the first. Stopping when the camera reads the target lands about 2 units dark every time (carry-over); the predictive law stays on target.])

#figure(image("figures/sim_montecarlo.svg", width: 96%),
  caption: [#d.sim.N random toasts. Predictive stop: mean #f(d.sim.mc_predictive.mean, n: 2), σ #f(d.sim.mc_predictive.sd, n: 2), 95 % within ±#f(d.sim.mc_predictive.p95, n: 2). Stop at target: mean #f(d.sim.mc_threshold.mean, n: 2) (always a bit dark). Fixed timer: mean #f(d.sim.mc_timer.mean, n: 2), σ #f(d.sim.mc_timer.sd, n: 2), #d.sim.mc_timer.burnt burnt.])

#figure(image("figures/sim_learning.svg", width: 92%),
  caption: [Learning from a bad first guess ($tau_c$ = 20 s, from the toaster-oven draft): the first toast ends #f(d.sim.learn_first, n: 1) too light, and after about ten toasts the error is within a few tenths. Learned values: $tau_c$ = #d.sim.tau_learned s, $b$ = #f(d.sim.bias_learned, n: 2).])

// ============================================================================ 9
= The face

The face is one wide *6.67" flexible AMOLED* (2400 × 1080, 20:9, 450 cd/m², 1.2 mm thick, #link("https://www.dfrobot.com/product-3113.html")[DFRobot DFR1262]) behind a black glass face plate. AMOLED pixels that show black are *off*, so the eyes float on true black, the look you asked for. It ships with a MIPI-to-HDMI driver board and plugs into the Pi like a monitor, with no `config.txt` change: both of the Pi 5's MIPI connectors already belong to the cameras, and HDMI frees the SPI bus and five GPIOs the old pair of small eyes needed.

#table(columns: (auto, 1fr, 1fr, 1fr),
  [], [*DFRobot DFR1262 (pick)*], [Waveshare 5.5" HDMI AMOLED], [2 × 1.5" SSD1351 (v1)],
  [Panel], [6.67" flexible AMOLED, 1.2 mm], [5.5" AMOLED, toughened glass], [two 1.5" colour OLEDs],
  [Pixels], [2400 × 1080, 20:9: as wide as a visor], [1080 × 1920, portrait by default], [2 × 128 × 128],
  [Link], [HDMI + 5 V micro-USB, ≈3 W], [HDMI + USB touch], [SPI1 + 5 GPIOs],
  [Plus], [bendable: a curved visor is possible], [5-point touch, 170° view], [cheap, tiny],
  [Catch], [no touch, no cover glass of its own], [bare panel is fragile; narrower face], [two separate eyes, no room for a HUD],
  [Price], [199 USD], [about 120 to 150 USD], [about 50 €],
)

Sources: #link("https://www.cnx-software.com/2026/05/08/6-67-inch-flexible-amoled-display-works-with-raspberry-pi-lattepanda-sbc-hdmi/")[CNX Software], #link("https://www.waveshare.com/product/raspberry-pi/displays/oled/5.5inch-hdmi-amoled.htm")[Waveshare], #link("https://waveshare.com/wiki/5.5inch_HDMI_AMOLED")[Waveshare wiki]. The DFRobot wins because a 20:9 strip is the shape of a face, the glass plate in front protects it, and nobody pokes a toaster's eyes anyway.

*Style: Cozmo, but white.* The eyes borrow the language of Anki's Cozmo, Living.ai's EMO and the open-source #link("https://github.com/FluxGarage/RoboEyes")[FluxGarage RoboEyes] library: two solid, blocky, rounded rectangles, no pupils, no highlights. Every expression comes from *shape*: lids cut in from the top (flat for focus, slanted for anger or worry), an elliptical cut from below turns an eye into a happy arch, one eye grows when curious, both hop when excited. That is why the style reads from across a kitchen. White everywhere; red only for ABORT, so red always means something is wrong.

#figure(image("figures/faces.png", width: 100%), placement: auto,
  caption: [Every mood, drawn by the same `face.py` that drives the panel (960 × 432 frame, shown 2.5× larger on the panel; interlace off here so the shapes read at this size). The dim strip only appears while toasting: #ls, a bar from raw bread to dark toast with your target tick and a dot in the bread colour the camera measures, time left and slot temperature.])

#table(columns: (auto, 1fr, 1fr),
  [Mood], [When], [Look],
  [sleepy], [READY, nothing happening], [low, dim slits, floating z's, slow blinks],
  [curious], [READY, bread detected], [one eye bigger, glancing around],
  [focused], [TOASTING], [flat lowered lids, slight frown],
  [excited], [less than 20 s left], [big, round, bouncing],
  [happy], [DONE (popped on target)], [happy arches, a little hop],
  [worried], [warning (glare, weak LED signal)], [inner corners up],
  [alarm], [ABORT], [red, angry slant, shaking; the reason in the strip],
  [off], [2 minutes idle], [every pixel off],
)

*Motion.* Moods never snap: size, lids, tilt, arch and position all ease toward the new mood with an 80 ms time constant. Blinks squash the eye to a line and back in under 0.2 s at random 2 to 5 s intervals (twice as slow when sleepy). Glances are quick saccades, and the eye on the far side shrinks a little, which fakes a turn of the head.

*Burn-in.* OLEDs age where they are lit, and a pair of eyes is the worst case: same place, all day. Cozmo's own SDK documents the fix this face copies: its screen is drawn interlaced, only every other line lit, and the lines swap at least every 30 s to prevent burn-in (#link("https://data.bit-bots.de/cozmo_sdk_doc/cozmosdk.anki.com/docs/generated/cozmo.oled_face.html")[Cozmo SDK]). Here the eyes are drawn 2 rows on, 2 rows off (0.32 mm bands on the panel) and swap every 30 s and on every mood change, so no pixel is lit more than half the time: half the wear, half the eye power, and the Cozmo scanline look up close. Figure @interlace shows it up close. On top of that the eyes never sit still, the frame drifts ±2 px, the strip is dim and temporary, and the screen goes black after 2 minutes of nothing.

#figure(image("figures/interlace.png", width: 52%),
  caption: [The interlace up close (left eye, 3× nearest-neighbour): the rows lit now are dark 30 s later, so every pixel shares the wear.]) <interlace>

*Render budget.* `face.py` draws a frame with Pillow in about 2 ms on the machine that made this report (allow ≈10 ms on the Pi 5). Only that small frame is uploaded; the GPU scales it 2.5× with nearest-neighbour, so 2 frame rows become exactly 5 panel rows and the interlace stays even. The face runs in its own 30 fps thread, so a slow frame or a stuck HDMI flip can never delay the plug heartbeat or the stop decision.

*Heat.* The panel is rated −20 to 60 °C (#link("https://littlebirdelectronics.com.au/products/6-67-flexible-amoled-display-for-lattepanda-raspberry-pi-2400x1080-450cd-m-bendable-screen")[Little Bird, DFRobot data]). It faces away from the toaster, on the cool side of the shell and the polished shield, and the front camera's DS18B20 sits in the same shell.

// ============================================================================ 10
= Safety engineering

== Four independent layers

#table(columns: (auto, 1fr, 1fr),
  [Layer], [What], [Still works if...],
  [0, the toaster], [its own browning timer (set to max), thermal fuse, latch], [everything electronic in the kit is dead],
  [1, the plug], [`toggle_after` dead-man (#d.elec.deadman_s s), over-power limit (2000 W), overheating protection], [the Pi, the code or the Wi-Fi is dead],
  [2, the controller], [interlocks: thermocouple, flames (dT/dt), burning (#ls < 38), camera stale, empty slot, max time, relay weld], [the camera or one sensor fails],
  [3, you], [the kitchen smoke alarm; never leave it running unattended while you're away], [all of the above fail],
)

== Failure modes and effects

#table(columns: (1fr, 1fr, 1fr, auto),
  [Failure], [Detection], [Reaction], [Residual risk],
  [Pi crash / code hang], [plug timer, systemd watchdog], [off ≤ #d.elec.deadman_s s, service restarted], [#f(d.deadman.dL, n: 1) #ls darker (sim)],
  [Wi-Fi down], [plug timer; RPC errors ×3], [off ≤ #d.elec.deadman_s s, ABORT], [same],
  [Relay welded closed], [power > 30 W while commanded off], [ABORT, "unplug at the wall" on the face], [toaster's own timer],
  [Thermocouple open / shorted], [MAX31855 fault bits], [ABORT, pop], [none],
  [Camera dead / frozen], [no valid frame for 3 s], [ABORT, pop], [none],
  [Glare / LED failure], [saturation fraction, signal level], [frame rejected, worried face; stale → ABORT], [none],
  [Bread catches fire], [#ls < 38, slot exhaust rising > 4 K/s], [ABORT, pop], [smoke alarm],
  [Toaster stops itself], [power < 50 W for 2 s], [DONE, no learning], [none],
  [Camera overheats], [DS18B20 next to it], [warning, ABORT above 48 °C], [none],
  [Pi PSU on the smart plug], [design rule], [never do it], [-],
)

== Electrical

At 230 V the toaster draws #d.elec.I A. At the top of the normal supply band (+10 %, 253 V) a resistive load's power rises with $V^2$ to #d.elec.P_hi W and #d.elec.I_hi A: #d.elec.P_margin_pct % of the plug's 2500 W rating, with a current margin of #d.elec.I_margin ×. The same $V^2$ effect is why a timer can't be trusted: ±10 % mains is ±21 % heat.

*Relay life.* The plug's relay is rated for #d.elec.relay_cycles switching cycles (#link("https://asia.shelly.com/products/shelly-plug-s-gen3")[Shelly]). This design switches it #d.elec.per_toast times per toast and lets the heartbeat re-arm the timer without changing the output, so it lasts #d.elec.toasts toasts, #d.elec.years_2_per_day years at two a day. Regulating temperature with the relay instead (10 s windows) would use about #d.elec.pwm_cycles_per_toast cycles per toast and wear it out in about #d.elec.pwm_months_2_per_day months: that is why the toaster's own electronics keep the heat and the AI only decides *when to stop*.

== Thermocouple

Use an *ungrounded* (insulated) junction: the MAX31855 does not support grounded thermocouples and reports a fault if the probe touches ground (#link("https://learn.adafruit.com/thermocouple?view=all")[Adafruit]). The glass-braid type-K probe is good to 500 °C (#link("https://www.adafruit.com/product/270")[Adafruit 270]). Mount it at the *end* of the slot, 2 cm below the top, where it samples the exhaust and stays out of the carriage's way.

== Materials

Nothing printed in PLA near the toaster (it softens around 60 °C); print the visor, posts and pod in ASA or PETG, keep 2 cm of air between any printed part and the toaster body, and use aluminium for the heat shields. The face plate is ordinary black acrylic, 11 cm from the glass.

== Network

The Pi binds its API to its own LAN address and its nftables policy is default-deny, allowing port 8400 only from your laptop's and phone's single addresses and SSH only from the laptop (`deploy/nftables-toaster400.nft`). The firewall stays on. The plug gets a password, its cloud connection disabled, and, if your router has an IoT zone, a rule that only the Pi's IP may reach the plug's IP on TCP 80 and the plug may not reach the internet (`deploy/openwrt-iot-zone.uci`).

// ============================================================================ 11
= Buying guide

Prices are what I found in December 2026, including VAT, rounded; check before you buy. Raspberry Pi prices have been rising all year because of memory costs: the 4 GB Pi 5 lists at 110 USD after the latest rounds (#link("https://www.phoronix.com/news/Raspberry-Pi-5-2GB-Price-77.50")[Phoronix]) and a French distributor shows it at 145.80 € (#link("https://fr.rs-online.com/web/p/raspberry-pi/0219253")[RS]).

#let bom = (
  ("Windowed pop-up toaster", "glass sides, quartz elements, electronic controls (magnet latch), EU plug", "Magimix Vision", 219),
  ("Raspberry Pi 5, 4 GB", "the brain; 2 GB also works", "official resellers", 140),
  ("Active Cooler + 27 W USB-C PSU + 32 GB A2 microSD", "official PSU, separate socket", "official", 30),
  ("2 × Camera Module 3 Wide (IR-cut, not NoIR)", "wide = 102° view at 20 cm; IR-cut avoids element IR", "Raspberry Pi", 75),
  ("2 × Pi 5 camera cable 300 mm", "22-pin mini to 15-pin", "Raspberry Pi", 6),
  ("6.67\" flexible AMOLED 2400×1080 + MIPI-to-HDMI driver", "the face; true black; 199 USD + VAT", "DFRobot DFR1262", 205),
  ("Micro-HDMI to HDMI cable, 30 cm", "Pi 5 to the driver board (not in the kit)", "any", 8),
  ("Shelly Plug S Gen3", "12 A, power meter, local API", "shelly.com", 24),
  ("MAX31855 breakout", "K-type, fault detection", "Adafruit 269", 17),
  ("Glass-braid K thermocouple", "ungrounded bead, 500 °C", "Adafruit 270", 11),
  ("2 × high-CRI (≥ 90) 5 V LED bar + logic MOSFET", "light source for differencing", "any", 18),
  ("2 × 30 mm 5 V fan, 2 × DS18B20", "camera cooling + its thermometer", "any", 14),
  ("Polished aluminium sheet 0.5-1 mm", "heat shields", "DIY store", 8),
  ("White unglazed porcelain chip", "reference chip, about 2 × 2 cm", "a spare tile", 2),
  ("ASA or PETG filament (≈300 g), M3 screws, wire", "visor, posts, pod", "any", 28),
  ("Black acrylic 3 mm, 21 × 8.5 cm", "face plate in front of the AMOLED", "any", 6),
  ("2 buttons, active buzzer, base plate", "orange = level, black = acknowledge", "any", 22),
)
#table(columns: (1.15fr, 1.4fr, auto, auto),
  [Part], [What to look for], [Example], [≈ €],
  ..bom.map(r => (r.at(0), r.at(1), r.at(2), str(r.at(3)))).flatten(),
  [*Total*], [], [], [*#bom.map(r => r.at(3)).sum()*],
)

The face is the big line, about a quarter of the kit; the budget (R10) went from 700 € to 850 € for it. The 2 GB Pi 5 also works if you need some of it back.

#note([Don't buy], color: red)[NoIR cameras (they see the elements' infrared). A toaster with a purely mechanical timer: it must release its latch when power is cut (test T5). Unbranded "40 A" SSRs. PLA for anything near the toaster. Grounded-junction thermocouples (the MAX31855 can't read them).]

// ============================================================================ 12
= Assembly tutorial

Every step ends with a check. Don't start the next step until it passes.

#let step(n, title, img, body) = block(breakable: false, below: 1.1em)[
  #grid(columns: (1.05fr, 1fr), gutter: 12pt,
    image(img, width: 100%),
    [#text(13pt, weight: "semibold", font: "Inter Display")[#text(fill: toast)[Step #n] · #title] \ #v(2pt) #body])
]

#step(1, "Toaster on the base plate", "renders/step1.png")[
  Stick four rubber feet under the base plate. Place the toaster so its front window is centred on the visor posts' holes and its lever end overhangs nothing. Set the toaster's own browning dial to *maximum*: its timer becomes the last backstop. \
  *Check:* toaster works normally plugged directly into the wall (T5 later through the plug).]

#step(2, "Slot-end thermocouple", "renders/step2.png")[
  Clip the glass-braid probe to the top shell at the slot end so the bead hangs 2 cm down, beyond the end of the bread and clear of the carriage, guides and elements. Run the lead down the end block to the pod, away from the lever and the windows. \
  *Check (T1, T2):* ice water reads 0 ± 2 °C, boiling water 100 ± 2 °C; unplugging it gives an "open" fault.]

#step(3, "Rear camera", "renders/step3.png")[
  Mount camera + polished shield + fan on the rear post, lens on the window centre line, #d.thermal.gap_mm mm from the glass; its LED bar goes *above* the camera. \
  *Check:* live preview shows both slices with margin on every side.]

#step(4, "Front visor with the face", "renders/step4.png")[
  Assemble from the face out: black face plate, the AMOLED (a few dots of neutral silicone on its back; never fold the FPC), its driver board, shell, camera behind the middle of the face, fan, polished shield; LED bars on the hood above. Bolt it to the posts, #d.thermal.gap_mm mm from the window, level. \
  *Check:* `face.py` demo shows all emotions; the LED reflection stays above the bread in the preview.]

#figure(labelled("renders/exploded.png", anchors.at("exploded", default: (:)), w: 62%, aspect: 1400 / 1100),
  caption: [Visor stack, exploded. 1 black face plate, 2 the 6.67" AMOLED, 3 shell and posts, 4 fan, 5 camera board and lens, 6 polished heat shield with aperture, 7 LED bars and hood.])

#step(5, "Electronics pod", "renders/step5.png")[
  Pi 5 with Active Cooler, MAX31855 on SPI0, the AMOLED driver on micro-HDMI 0 and a USB-A port, both CSI ribbons, the LED MOSFET, fans, DS18B20s, buttons and buzzer, wired per the pin map (§6.3). Strain-relieve every cable at the pod; nothing may touch the toaster body. \
  *Check:* `pytest` passes on the Pi; `systemctl status toaster400` is active.]

#step(6, "Power", "renders/step6.png")[
  Shelly Plug S Gen3 in the wall socket, the toaster plugged into it. The Pi's supply goes into a *different* socket. In the plug's local web page: set a password, disable the cloud, keep it on a fixed address. \
  *Check (T4, T5, T6):* pull the Pi's power while READY: the plug goes off within 6 s. Switch the plug off mid-toast: the toast pops within 1 s. In READY, the relay never clicks.]

#figure(image("renders/electronics.png", width: 88%),
  caption: [Bench wiring before it goes in the pod: Pi 5 with the MAX31855 (blue) on SPI0, the 6.67" AMOLED with its FPC and MIPI-to-HDMI driver board on micro-HDMI 0 (5 V from a USB-A port), the LED MOSFET, the buzzer, the thermocouple and a camera ribbon.])

// ============================================================================ 13
= Software and calibration

== Install

```sh
# Raspberry Pi OS 64-bit, then:
sudo apt install python3-picamera2 python3-lgpio git
sudo useradd -r -G gpio,spi,video toaster
sudo git clone https://github.com/luniiya/AI-toaster-6000 /opt/toaster400
python3 -m venv --system-site-packages /opt/toaster400/venv
/opt/toaster400/venv/bin/pip install -r /opt/toaster400/deploy/requirements.txt
sudo nvim /boot/firmware/config.txt        # append deploy/config.txt.snippet, reboot
sudo install -d /etc/toaster400 /var/lib/toaster400
sudo cp /opt/toaster400/deploy/toaster400.toml /etc/toaster400/
sudo nvim /etc/toaster400/toaster400.toml  # plug IP, your IPs, ROIs
sudo cp /opt/toaster400/deploy/toaster400.service /etc/systemd/system/
sudo systemctl enable --now toaster400
```

== Dead-man heartbeat, as it goes over the wire

```sh
# every second while the plug should be on: re-arms the on-device timer
curl --digest -u admin:$PASS "http://192.168.1.60/rpc/Switch.Set?id=0&on=true&toggle_after=5"
# cut = pop
curl --digest -u admin:$PASS "http://192.168.1.60/rpc/Switch.Set?id=0&on=false"
```

== Calibration

+ *Exposure (T7).* LED on, empty slot: raise `exposure_us` until the brightest bread-area pixels peak near 200/255 with the elements cold. Cover the LED: the differenced signal must drop below 0.005.
+ *ROIs and chip (T8).* Draw one box per slice on each camera, and one on the reference chip. Record the empty-slot #ls.
+ *Doneness ladder (T9).* Toast five slices at targets 70, 66, 62, 58 and 54. Put them in a row, pick your favourite, set `target_L`. The orange button cycles light / medium / dark around it.
+ *Break-in.* The first ≈10 toasts teach $tau_c$ and the bias. Watch them in `/api/status` (log events "learned").

// ============================================================================ 14
= Test plan

#table(columns: (auto, 1fr, 1fr),
  [Test], [Procedure], [Pass],
  [T1], [Thermocouple in ice water, then boiling water], [0 ± 2 °C, 100 ± 2 °C],
  [T2], [Unplug the thermocouple mid-toast], [ABORT + pop < 1 s],
  [T3], [Thermocouple taped to the outer front glass, 3 toasts back to back], [max glass → camera < 45 °C on the §7.3 curve],
  [T4], [`systemctl kill -s SIGKILL toaster400`, then pull the Pi's power], [plug off ≤ 6 s each time],
  [T5], [Plug off from its web page mid-toast], [toast pops ≤ 1 s, every time],
  [T6], [60 s in READY], [no relay click, output stays on],
  [T7], [LED covered vs uncovered; reference chip #ls with elements cold vs hot], [signal < 0.005 vs > 0.05; Δ#ls < 1],
  [T8], [ROIs drawn, chip and empty slot recorded], [presence detection correct 10/10],
  [T9], [Doneness ladder], [you pick a target],
  [T10], [5 toasts back to back at the target], [every one within ±2.3 #ls],
  [T11], [Set `burnt_L` to 70 temporarily, toast], [ABORT + pop + red eyes at #ls 70],
  [T12], [Plug commanded off, read its meter], [< 5 W],
  [T13], [`nmap` from a non-listed device; from the laptop], [8400 filtered; open],
  [T14], [Leave it alone for 3 minutes], [screen black (every pixel off)],
)

// ============================================================================ 15
= Roadmap

- *Taste learning:* after each toast press "too light / perfect / too dark"; a run-to-run update moves `target_L` toward your taste, per bread type.
- *Big model, safely:* a small vision-language model on a GPU box on your LAN recognises the bread ("sourdough: target 58") and answers "make it like yesterday". Advisory only: it can suggest a target, never cut or hold power.
- *Phase 2 hardware:* internal SSRs for separate top and bottom element control (needs a qualified person for the mains side), a third camera on the slot for bagels.
- *Refit the model:* the Pi logs #ls, temperatures and power for every toast; fit `q_max`, the drying water and $k_150$ to your toaster and the simulator becomes a measured model.

// ============================================================================ appendix
#set heading(numbering: "A.1")
#counter(heading).update(0)

= Derivations

== View factor, camera to window

Differential area to a parallel rectangle $a times b$ at distance $c$, normal through one corner, with $A = a\/c$, $B = b\/c$:

$ F = 1/(2 pi) (A/sqrt(1 + A^2) arctan B/sqrt(1 + A^2) + B/sqrt(1 + B^2) arctan A/sqrt(1 + B^2)) $

The centred camera sums four such rectangles of 150 × 83 mm at #d.thermal.gap_mm mm: $F$ = #d.thermal.F.

== Toaster model used in the simulation

Element output $phi$ (first order, 6 s on, 3 s off, scaled by $(V/230)^2$); slot structure temperature $T_b$ heated by 30 % of the electrical power; bread surface layer (1.5 mm, $C_s$ = 1100 J/m²K) heated by radiation ($q_max phi$, $q_max$ = 8 kW/m²), convection from air at $T_b + 90 phi$ and radiation from the structure, losing heat into the crumb ($G_i$ = 38 W/m²K); evaporation clamps it at 100 °C until 0.16 kg/m² of water is gone; then $L^*$ follows the Arrhenius first-order law with $E_a$ = 66 kJ/mol and $k_150$ = 0.034 /min (twice the pastry value, to match typical toasting times). After the pop the surface cools in room air. All of it is in `analysis/toastsim.py`.

= Sources

#set text(9pt)
- Toasting physics: #link("https://en.wikipedia.org/wiki/Toast_(food)")[Wikipedia, Toast]; #link("https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11234559")[US 11234559, Apparatus for heating food]; #link("https://mro.massey.ac.nz/handle/10179/5549")[Massey University, kinetics of high temperature browning]; #link("https://research.wur.nl/en/publications/characterization-of-the-maillard-reaction-in-bread-crisps/")[Capuano et al., Maillard reaction in bread crisps]; #link("https://www.gov.uk/government/publications/acrylamide/acrylamide")[FSA acrylamide guidance].
- H100: #link("https://www.colfax-intl.com/nvidia/nvidia-h100")[Colfax H100 specifications]; #link("https://forums.developer.nvidia.com/t/power-consumption-of-gpus-does-not-go-above-100w-nvidia-smi/256737")[NVIDIA forum nvidia-smi output]; #link("https://www.cloudzero.com/blog/h100-gpu-cost/")[CloudZero H100 cost]; #link("https://infoscience.epfl.ch/entities/publication/549840d0-5ed2-4d0b-92d1-584e8ed2faaa")[EPFL/SINTEF high-temperature heat pump].
- Toasters: #link("https://www.trustedreviews.com/reviews/magimix-vision-toaster")[Trusted Reviews, Magimix Vision]; #link("https://www.digitec.ch/en/s1/product/magimix-vision-toasters-5656034")[digitec]; #link("https://currys.co.uk/products/magimix-vision-2slice-toaster-silver-10291380.html")[Currys]; #link("https://coolblue.be/en/product/601179/magimix-le-vision-toaster-matte-chrome.html")[Coolblue]; #link("https://www.rtings.com/toaster/reviews/dash/clear-view-long-slot")[RTINGS, Dash Clear View]; #link("https://www.tomsguide.com/home/home-appliances/dash-clear-view-toaster-review")[Tom's Guide, Dash Clear View].
- Plug: #link("https://www.shelly.com/products/shelly-plug-s-gen3-1")[Shelly Plug S Gen3]; #link("https://asia.shelly.com/products/shelly-plug-s-gen3")[Shelly specs (switching cycles)]; #link("https://shelly-api-docs.shelly.cloud/gen2/ComponentsAndServices/Switch")[Shelly Switch API]; #link("https://www.home-assistant.io/actions/shelly.command/")[Home Assistant, Shelly command].
- Raspberry Pi: #link("https://www.raspberrypi.com/documentation/accessories/camera-module-3.html")[Camera Module 3 docs]; #link("https://datasheets.raspberrypi.com/camera/sensor-assembly-product-brief.pdf")[sensor assembly brief]; #link("https://www.raspberrypi.com/products/ai-hat-plus-2/")[AI HAT+ 2]; #link("https://www.phoronix.com/news/Raspberry-Pi-5-2GB-Price-77.50")[Phoronix, Pi 5 prices]; #link("https://fr.rs-online.com/web/p/raspberry-pi/0219253")[RS France, Pi 5 4 GB]; #link("https://www.ultralytics.com/blog/raspberry-pi-object-detection")[Ultralytics, YOLO on Pi 5].
- Sensors and parts: #link("https://learn.adafruit.com/thermocouple?view=all")[Adafruit MAX31855 guide]; #link("https://www.adafruit.com/product/270")[Adafruit glass-braid thermocouple]; #link("https://protosupplies.com/inferior-counterfeit-fotek-ssr-25-solid-state-relays-on-the-market/")[ProtoSupplies, counterfeit SSRs]; #link("https://www.digikey.com/es/maker/projects/how-to-build-a-solder-reflow-oven/6c52df4782084f8d97c62d1349df058f")[DigiKey, reflow oven build].
- Face: #link("https://www.dfrobot.com/product-3113.html")[DFRobot DFR1262]; #link("https://www.cnx-software.com/2026/05/08/6-67-inch-flexible-amoled-display-works-with-raspberry-pi-lattepanda-sbc-hdmi/")[CNX Software]; #link("https://littlebirdelectronics.com.au/products/6-67-flexible-amoled-display-for-lattepanda-raspberry-pi-2400x1080-450cd-m-bendable-screen")[Little Bird (DFR1262 specs)]; #link("https://www.waveshare.com/product/raspberry-pi/displays/oled/5.5inch-hdmi-amoled.htm")[Waveshare 5.5" HDMI AMOLED]; #link("https://waveshare.com/wiki/5.5inch_HDMI_AMOLED")[Waveshare wiki]; #link("https://data.bit-bots.de/cozmo_sdk_doc/cozmosdk.anki.com/docs/generated/cozmo.oled_face.html")[Cozmo SDK, oled_face (interlace)]; #link("https://github.com/FluxGarage/RoboEyes")[FluxGarage RoboEyes].
- Thermal: #link("https://support.aeg.co.uk/support-articles/article/oven-front-panel-door-gets-hot")[AEG, oven door temperatures].
- Electricity price used: EDF Tarif Bleu base, 0.2001 €/kWh from 1 August 2026 (#link("https://particulier.edf.fr/fr/accueil/guide-energie/electricite/prix-kwh-electricite.html")[EDF]).
