# LCARS LIGHTS — WS2812B controller for Raspberry Pi Pico W

> STAR TREK ® and related marks are trademarks of CBS Studios Inc. All rights reserved.  
> LCARS-lights is in no way affiliated with CBS Studios Inc.  
> LCARS was designed by graphic artist Michael Okuda.

A MicroPython program for the Pico W that runs a WS2812B LED strip. You control it from an LCARS-style web page on your local network, and a single momentary switch turns the lights on and off.

* 61 patterns in 9 groups: Basic, Motion, Rainbow, Sparkle, Nature, Holiday, Starfleet, Party
* 3 colors you choose, plus brightness, speed and intensity sliders
* 8 named presets stored on the Pico
* Remembers the last settings after a power cut
* Fades smoothly on and off, and has a built-in current limiter to protect your power supply
* If it can't join your Wi-Fi, it starts its own access point
* A simple HTTP API for curl and home-automation tools
* Works with Amazon Alexa on your local network, with no cloud service or account

---

## 1. Wiring

```
 5 V PSU (+) ──────────────┬──────────── Strip +5V
                           └──── Pico VSYS (pin 39)   ← optional: power the Pico from the same supply*
 5 V PSU (−) ──────────────┬──────────── Strip GND
                           └──── Pico GND  (pin 38)   ← REQUIRED common ground

 Pico GP16 (pin 21) ──[330 Ω]─────────── Strip DIN   (data in, the arrow end)

 Pico GP15 (pin 20) ──── switch ──── Pico GND (pin 18)
```

* The strip's data and power wires use pins on one side of the Pico (GP16, GND, VSYS), and the switch uses the other side (GP15, GND). On a carrier board such as the OSOYOO, the strip's wires land on one terminal strip and the switch's on the other, so you can tell them apart at a glance. Firmware before 1.2.1 sent strip data on GP0; to keep that wiring, set `LED_PIN = 0` in your `config.py`.
* **Common ground is required.** Without it the data signal won't work.
* Put a **1000 µF capacitor** across the strip's +5V and GND near where power comes in.
* **Logic level:** the Pico sends 3.3 V data. Most WS2812B strips accept that, but some don't (you'll see flicker or wrong colors). If yours doesn't, add a 74AHCT125 or 74HCT245 level shifter between GP16 and DIN.
* **Power:** each LED can draw up to ~60 mA at full white. 60 LEDs ≈ 3.6 A. Set `MAX_MILLIAMPS` in `config.py` to match your supply. On long strips, feed 5 V in at both ends.
* \*If you power the Pico through VSYS from the 5 V supply, don't plug in USB at the same time unless you add a Schottky diode on VSYS (see the Pico W datasheet). The simplest setup is to power the Pico from USB and the strip from its own supply, with the grounds joined.
* The switch needs no resistor. The Pico's internal pull-up is used.

### Suggested parts

The author built his LCARS Lights with the parts below, or parts like them. He receives no affiliate payment or other reward from any seller listed here.

![LCARS Lights on an OSOYOO breakout board](docs/images/osoyoo-build.jpg)

*The author's build on the OSOYOO board. The strip plugs into the JST connector at the top: red (+5 V) to VSYS, white (ground) to GND and green (data) to GP16, all on one terminal strip. The switch's red and black leads run to GP15 and GND on the opposite strip. The 12 V supply plugs into the barrel jack at the lower left.*

| Part | What the author used | A similar part you can buy | Notes |
|---|---|---|---|
| Pico carrier board | [OSOYOO Breakout Board for Pico Series v1.0](https://osoyoo.com/?p=58509) | [DFRobot Terminal Block Board for Pico (DFR0924)](https://www.digikey.com/en/products/detail/dfrobot/DFR0924/18069306) | Both boards take 7 V or more on a barrel jack or screw terminal and make the Pico's power, so one 12 V supply runs everything. Both put every pin on a screw terminal and light an LED for each pin. The OSOYOO board also comes with a clear acrylic mounting plate, an on/off switch and a reset button. Its onboard 5 V converter delivers up to 2 A. The author runs his 300-LED strip from the board's VSYS terminal, where the board's 5 V converter feeds the Pico, with `MAX_MILLIAMPS` keeping the strip's draw inside that 2 A; for full-brightness white on a long strip, use a separate 5 V converter. |
| Power supply | ALITOVE ALT-1205, 12 V DC, 5 A (60 W) | [Adafruit 12 V 5 A switching supply (#352)](https://www.adafruit.com/products/352) | Use a 2.1 mm center-positive barrel plug. The OSOYOO board accepts 7–12 V (18 V at most). |
| 12 V → 5 V converter for the strip | Any converter rated for your strip's current | [Pololu 5 V, 9 A step-down regulator D24V90F5 (#2866)](https://www.pololu.com/product/2866) | 300 LEDs at full white can draw far more than any small converter supplies. Set `MAX_MILLIAMPS` in `config.py` below the converter's rating. |
| On/off button | Square panel button with a pre-wired two-wire lead | [Adafruit 16 mm panel-mount momentary pushbutton, black (#1505)](https://www.adafruit.com/products/1505) | Any normally-open momentary button works. Wire one side to the GP15 terminal and the other to the GND terminal two below it, on the right-hand terminal strip. |
| Strip connector | 3-pin JST SM plug and socket | [Adafruit 3-pin JST SM plug + receptacle set (#1663)](https://www.adafruit.com/products/1663) | Most WS2812B strips ship with this connector, so you can unplug the strip from the controller. |

**Wiring with a carrier board.** Plug the 12 V supply into the carrier board's barrel jack. For a strip that stays under about 1.5 A, take its 5 V from the board's VSYS terminal (not VBUS, which carries power only when a USB cable is plugged in) and its ground from a GND terminal, and set `MAX_MILLIAMPS = 1500` in `config.py` so the firmware holds it there. For more current, feed the same 12 V to a separate 5 V converter, run its output to the strip's +5V and GND, and join the strip's GND to a GND terminal on the carrier board. Connect the GP16 terminal through the 330 Ω resistor to the strip's DIN, and the button between GP15 and the GND terminal two below it. The strip's wires all land on the board's left-hand terminal strip and the button's on the right-hand strip. Leave the board's 3V3/5V selector on 3V3; it sets only the voltage on the red V header pins. Switch the board off before you plug in a USB cable, so the USB port and the 12 V supply never feed the Pico at the same time. With the board off and USB plugged in, the strip draws its power from your computer's USB port through the Pico, so unplug the strip or keep the brightness low while you program the Pico.

## 2. Install MicroPython on the Pico W

1. Download the latest **Pico W** firmware (`RPI_PICO_W-*.uf2`, version 1.22 or newer) from <https://micropython.org/download/RPI_PICO_W/>
2. Hold **BOOTSEL**, plug the Pico into USB, and release. A drive called `RPI-RP2` appears.
3. Drag the `.uf2` file onto it. The Pico reboots into MicroPython.

## 3. Configure

Your settings live in `config.py`, which is **not** in the repository, so your Wi-Fi password stays private. Create it from the example:

```bash
cp config.py.example config.py        # Windows: copy config.py.example config.py
```

Then edit `config.py`. At minimum, set:

```python
WIFI_SSID = "YourNetworkName"
WIFI_PASSWORD = "YourNetworkPassword"
NUM_LEDS = 60
```

The pins, color order, current limit, button behavior and access-point details are all in the same file. Git ignores `config.py`, so `git pull` never touches it. When a new version adds a setting, compare your file with `config.py.example` and copy over anything new.

## 4. Copy the files

**With Thonny** (easiest): open Thonny, choose *Run → Configure interpreter → MicroPython (Raspberry Pi Pico)*. Then in the *Files* pane, select every `.py` file (including your `config.py`, not the `.example`) and the `www` folder, right-click and choose **Upload to /**.

**With mpremote:**
```bash
pip install mpremote
cd lcars-lights
mpremote mkdir :www
mpremote cp main.py config.py ws2812.py colors.py patterns.py engine.py web.py net.py button.py hue.py :
mpremote cp www/index.html :www/index.html
mpremote reset
```

The Pico should end up with this layout:
```
/main.py  /config.py  /ws2812.py  /colors.py  /patterns.py
/engine.py  /web.py  /net.py  /button.py  /hue.py  /www/index.html
```

## 5. Use it

When the Pico starts, the lights come back with your last settings. The onboard LED blinks while it connects to Wi-Fi and stays on once it's connected. The address is printed in Thonny's shell, for example `LCARS LIGHTS ready at http://192.168.1.57/`.

* Open **http://lcars-lights.local** (works on most networks) or the IP address shown.
* Your router can give the Pico a fixed address (a "DHCP reservation") so it never changes.
* If Wi-Fi fails, join the **LCARS-LIGHTS** network (password `makeitso1701d`) and open **http://192.168.4.1**.

**Switch:** a short press skips to the next pattern; if the lights are off, it turns them back on with the last pattern. Holding the switch for 0.8 s turns the lights on or off. To swap the two, set `LONG_PRESS_POWER = False`. To use the switch only for on/off, set `LONG_PRESS_NEXT_PATTERN = False`, and it will then toggle the moment it's pressed.

**Web page:** use CONTROL for power and sliders, COLORS for your three color channels, PATTERNS for the library, PRESETS to save and recall, and SYSTEM for diagnostics, theme choice (Lower Decks, Lower Decks PADD, Picard, Nemesis Blue, Voyager, TNG Classic) and optional beeps. The page checks the Pico every few seconds, so presses of the physical switch appear there too.

## 6. Amazon Alexa

The Pico pretends to be a Philips Hue bridge on your network. Alexa supports Hue bridges directly, so this needs no skill, no cloud service and no account, and it keeps working if your internet goes down. The Echo and the Pico must be on the same network.

**Set up**
1. In `config.py`, keep `ALEXA_ENABLED = True` and `HTTP_PORT = 80`. Choose the voice names in `ALEXA_NAME` and `ALEXA_PATTERNS`.
2. Copy the files and restart the Pico. It must be on your home Wi-Fi, because Alexa support turns off in access-point mode.
3. In the Alexa app, go to **Devices → + → Add Device → Philips Hue**. Choose the **Hue Bridge V1 (round)** option and let it search. You can also just say **"Alexa, discover devices."**
4. On the web page under SYSTEM, **ECHO DISCOVERY** shows when an Echo last searched for the Pico. If it says NEVER, the Echo isn't reaching the Pico (see below). The SYSTEM section also lists the last few commands Alexa sent, which shows what a voice command actually did.

**What you can say** (with the default names):
* "Alexa, turn on / off the strip lights"
* "Alexa, set the strip lights to 30 percent"
* "Alexa, set the strip lights to purple" (changes the primary color; if the current pattern ignores your colors, it switches to Solid)
* "Alexa, set the strip lights to warm white" / "cool white"
* "Alexa, turn on red alert" / "warp core" / "plasma" / "cave" / "ghost" (switches to that pattern; "Cave" is the fire, after the Fire Caves of Bajor in DS9, and "Ghost" is the candle, after the TNG episode "Sub Rosa")
* "Alexa, turn off red alert" (turns the strip off only if Red Alert is the pattern running)
* If you put these devices in an Alexa group, "Alexa, turn on <group>" keeps the pattern that was already running, instead of jumping to whichever pattern device Alexa happened to switch on last.

You can also group these with your other lights in the Alexa app, and use them in Alexa routines.

**If Alexa doesn't find the lights**
* Run discovery from your **newest Echo**. Some users report that only certain Echo models will find bridges like this one.
* An **Echo Show on its own** may refuse Hue lights without a real Hue bridge. An Echo Dot on the same account usually solves this.
* The router must pass **multicast** traffic. Turn off "AP/client isolation" and any "multicast/IGMP snooping" setting that blocks it. A separate guest network won't work.
* If you rename or reorder `ALEXA_PATTERNS`, delete the old devices in the Alexa app and discover again.
* **A pattern name sets a color instead.** Names containing "lights" or a color word (like "Rainbow Lights") get heard as "set your strip lights to a color". The SYSTEM panel's Recent Alexa commands line shows this as "Strip Lights on color". Rename the device to something like "Plasma".
* Amazon sometimes changes how Echo discovery works, which has broken this kind of setup for others before. If it stops working, the web page, the switch and the HTTP API are unaffected.

## 7. HTTP API

| Request | Effect |
|---|---|
| `GET /api/state` | current settings + diagnostics |
| `POST /api/state` (JSON) | change any of `on`, `pattern`, `colors`, `brightness` (1-255), `speed` (1-100), `intensity` (0-255), `toggle`, `step` |
| `GET /api/set?on=1&pattern=fire&color=%23ff6600&brightness=180` | same, as a URL (`color`, `color1`-`color3`) |
| `GET /api/toggle`, `/api/next`, `/api/prev` | quick actions |
| `GET /api/patterns` | list of pattern ids |
| `POST /api/presets` `{"slot":0,"action":"save"\|"load"\|"delete","name":"..."}` | presets |

Example: `curl "http://lcars-lights.local/api/set?pattern=red_alert"`

## 8. Home Assistant

LCARS Lights has its own Home Assistant integration. Each strip appears as a light, and all 61 patterns can be chosen as effects. From Home Assistant you can also share it with Apple Home and Google Home through a Matter bridge add-on, and use it in automations, scenes and dashboards.

**Requirements:** firmware 1.1.0 or newer (this version — copy the updated `engine.py` and `main.py` to your Pico) and Home Assistant 2025.1 or newer.

**Install with HACS** (recommended):
1. In Home Assistant open **HACS**, then the **⋮** menu (top right) → **Custom repositories**.
2. Add `https://github.com/bradploeger/LCARS-lights` with type **Integration**.
3. Search HACS for **LCARS Lights**, download it, and restart Home Assistant.

**Or install manually:** copy the `custom_components/lcars_lights` folder into the `custom_components` folder of your Home Assistant configuration, then restart.

**Add your strip:** if the Pico's `HOSTNAME` starts with `lcars` (the default is `lcars-lights`), Home Assistant finds it automatically. Look for a "Discovered" card under **Settings → Devices & services**. Otherwise click **Add integration → LCARS Lights** and enter the Pico's IP address. To add several strips, give each one a different hostname that starts with `lcars`, such as `lcars-kitchen` or `lcars-desk`.

**What you get for each strip**

| Entity | What it does |
|---|---|
| `light.<name>` | on/off, brightness, primary color, and every pattern as an **effect** |
| `number.<name>_speed` | animation speed (1–100) |
| `number.<name>_intensity` | pattern size/density (0–255) |
| `sensor.<name>_estimated_current` | estimated current draw (diagnostic) |
| `sensor.<name>_wi_fi_signal` | Wi-Fi signal strength (diagnostic, off by default) |

Picking a color while a pattern that uses its own colors is running (rainbow, fire, etc.) switches the strip to Solid in that color. Presses of the physical switch show up in Home Assistant within about 5 seconds.

Example automation action:
```yaml
action: light.turn_on
target:
  entity_id: light.lcars_lights
data:
  effect: Red Alert
  brightness: 200
```

The Alexa support built into the firmware still works alongside Home Assistant. If you'd rather reach Alexa through Home Assistant's Matter bridge, set `ALEXA_ENABLED = False` in `config.py` so the strip doesn't appear twice.

## 9. Add your own pattern

Open `patterns.py`, copy any small class, and give it a new id:

```python
@pattern("my_pattern", "My Pattern", "Custom", 2)   # id, name, group, colors used
class MyPattern(Pattern):
    def frame(self, e):
        for i in range(e.n):
            e.px[i] = e.c[0] if (i + e.t // 100) % 4 else e.c[1]
```

It appears in the web page automatically.

## Troubleshooting

* **Red and green swapped:** set `COLOR_ORDER = "RGB"`.
* **First LED flickers or colors are random:** add a level shifter, and check the common ground.
* **Low frame rate on very long strips (300+):** lower `FPS` to 25–30.
* **Occasional flicker:** firmware 1.2 sends LED data with DMA (`LED_DMA` in `config.py`) so Wi-Fi activity can't interrupt a frame, and its current limiter no longer pulses. If flicker remains, check the wiring, starting with the most common causes:
  1. **Common ground.** If the Pico and the strip have separate power supplies, connect their grounds together.
  2. **Level shifter.** Put a 74AHCT125 (or similar) between GP16 and the strip's DIN, so the strip gets a 5 V data signal.
  3. **Data line.** Keep the 330 Ω resistor close to DIN, and keep the data wire short.
  4. **Power injection.** On long strips, feed 5 V at both ends (and the middle of a 300-LED strip), so the far end doesn't sag.
* **Can't reach `.local`:** use the IP address; some Android versions don't resolve `.local` names.
* **See errors:** connect with Thonny and press Stop/Run to see the console output.

## Manifesto

I build every project by the principles in my personal manifesto on privacy, freedom, transparency and authenticity. LCARS Lights runs on your own network, and its control page links to the manifesto. Read the full text at [bradploeger.com/manifesto](https://bradploeger.com/manifesto/).

## License

The code is released under the [MIT License](LICENSE). The license covers this project's code only; it grants no rights to any Star Trek or LCARS trademarks.

## Legal

STAR TREK ® and related marks are trademarks of CBS Studios Inc. All rights reserved.

LCARS-lights is in no way affiliated with CBS Studios Inc.

LCARS was designed by graphic artist Michael Okuda.

The interface's look is inspired by the LCARS theme collection at thelcars.com. Its code was written for this project, and the project is not affiliated with that site.
