# ============================================================
#  LCARS LIGHTS - configuration
#  Edit this file, then copy it to the Pico W with the rest.
# ============================================================

# --- Wi-Fi (your home network) ---
WIFI_SSID = "YourNetworkName"
WIFI_PASSWORD = "YourNetworkPassword"
WIFI_COUNTRY = "US"           # two-letter country code for the radio
HOSTNAME = "lcars-lights"     # try http://lcars-lights.local on most networks

# If the Pico can't join your network within WIFI_TIMEOUT seconds it starts
# its own access point so you can still control the lights (http://192.168.4.1)
WIFI_TIMEOUT = 20
AP_SSID = "LCARS-LIGHTS"
AP_PASSWORD = "engage1701"    # at least 8 characters

# --- LED strip ---
NUM_LEDS = 60                 # number of LEDs on the strip
LED_PIN = 0                   # GPIO number for the strip's DIN (GP0 = physical pin 1)
COLOR_ORDER = "GRB"           # WS2812B is GRB; change to "RGB" if red/green look swapped
FPS = 40                      # animation frame rate

# Send LED data with the RP2040's DMA so Wi-Fi activity can't interrupt a frame
# (prevents occasional flicker, especially on long strips). Needs MicroPython
# 1.21 or newer; older firmware falls back automatically. Set False to disable.
LED_DMA = True

# Rough current limiter. Each WS2812B LED can draw ~60 mA at full white.
# Set this to what your 5 V power supply can deliver (minus a margin).
# 0 disables the limiter.
MAX_MILLIAMPS = 2000

# Fade time when switching the lights on or off (milliseconds)
FADE_MS = 400

# --- Momentary switch ---
# Wire one side of the switch to BUTTON_PIN and the other side to GND.
# The Pico's internal pull-up resistor is used, so no extra parts are needed.
BUTTON_PIN = 15               # GP15 = physical pin 20
BUTTON_ACTIVE_LOW = True      # True when the switch connects the pin to GND

# Short press always toggles the lights on/off.
# If True, holding the button for LONG_PRESS_MS advances to the next pattern.
LONG_PRESS_NEXT_PATTERN = True
LONG_PRESS_MS = 800

# --- Web server ---
HTTP_PORT = 80                # must stay 80 for Alexa

# --- Amazon Alexa (local, no cloud or account needed) ---
# The Pico pretends to be a Philips Hue bridge. After copying the files,
# open the Alexa app: Devices > + > Add Device > Philips Hue >
# "Hue Bridge V1 (round)" and start discovery, or say "Alexa, discover devices".
ALEXA_ENABLED = True

# The main light Alexa sees: on/off, brightness ("set ... to 40 percent"),
# colour ("set ... to blue") and white shades ("set ... to warm white").
ALEXA_NAME = "Strip Lights"

# Extra Alexa "lights" that each switch the strip to one pattern.
# "Alexa, turn on red alert" / "Alexa, turn off red alert".
# Format: ("name Alexa hears", "pattern id")  - up to 14 entries.
# Pattern ids are listed at http://<pico address>/api/patterns
# Pick names that don't clash with your other smart devices.
# If you rename or reorder these, delete the old ones in the Alexa app and discover again.
ALEXA_PATTERNS = [
    ("Red Alert", "red_alert"),
    ("Warp Core", "warp_core"),
    ("Rainbow Lights", "plasma"),
    ("Fireplace", "fire"),
    ("Candle Light", "candle"),
]
