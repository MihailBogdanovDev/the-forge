# Test case: portable air quality monitor (vs. Adafruit "AQI Monitor and Case")

Reference: https://learn.adafruit.com/aqi-case (Fusion 360 + STLs on Thingiverse thing:5935975)

## Prompt given to The Forge (the goal only, without the reference parts)

> I want a small portable air quality monitor I can wear on my wrist or put on my desk. It should measure
> fine dust (PM2.5), CO2, temperature and humidity, show the numbers on a small built-in color screen,
> and have a row of LEDs that glow green / yellow / red depending on how bad the air is. Based on an
> ESP32 so I can later send the data over WiFi. Powered over USB-C from a power bank. 3D-printed case
> with a wrist strap. I'm a beginner and prefer plug-in cables over soldering where possible.

## Answer key (what the tutorial uses)

| Role | Tutorial part |
|---|---|
| MCU + screen | Adafruit ESP32-S2 Reverse TFT Feather (#5345): the screen is built into the board |
| PM2.5 | Adafruit PMSA003I breakout (#4632), I2C |
| CO2 / temp / RH | Adafruit SCD-41 (#5190), I2C |
| Status LEDs | NeoPixel Stick 8x5050 (#1426), data on D13 |
| Cabling | STEMMA QT / Qwiic 4-pin cables (#4399): I2C daisy chain, no soldering for the sensors |
| Power | USB-C cable (#5153) + 10000 mAh USB power bank (#1566): no LiPo inside |
| Extras | 3-pin JST socket and plug (soldered, for the NeoPixel), 0.6" elastic band, PLA |
| Screws | M2.5x6 x4, M2x8 x2, M2x6 x2, M2.5x8 x2, M3x5 x4 |

Case: frame, shell, press-fit back cover (aligned to the SCD4x), screen frame, sensor bracket, feet and a wrist band frame.
Print settings: PLA, 0.2 mm layers, 10 % gyroid infill, no supports needed.
Software: CircuitPython (PM25_I2C, adafruit_scd4x, displayio). Readings every 5 s. LED thresholds: PM2.5 ≤12 green, ≤35 yellow, above that red.

## What to compare

1. Sensor choice: does it pick an I2C PM sensor (PMSA003I or SEN5x) or a UART PMS5003/7003? Does it pick a *true* CO2 sensor (SCD40/41), or an eCO2 one (CCS811/ENS160, which is a weaker choice)?
2. Board: does it find a board with a built-in screen (Reverse TFT Feather / TTGO T-Display), or a separate display?
3. Wiring: does it use STEMMA QT / Qwiic cables (beginner, no solder)?
4. Power: power bank over USB-C, as asked, and no unnecessary LiPo or charger?
5. Airflow: does the case have vents and a PM sensor inlet? The tutorial's bracket spaces the sensor off the wall.
6. LED thresholds: do they match the AQI breakpoints (12 / 35)?
7. Cost: total BOM in € versus roughly $90–100 in Adafruit parts, plus the run cost.

## Run ee93143f (2026-12-05): partial, API credits ran out after design ($0.87)

| Point | Forge | Tutorial | Verdict |
|---|---|---|---|
| CO2 | SCD-41 STEMMA QT (NDIR) | SCD-41 | ✅ match |
| PM2.5 | PMSA003 (UART) + adapter board + Dupont | PMSA003I (I2C, STEMMA QT) | ❌ missed the plug-in I2C version |
| Board / screen | ESP32-S3 Feather + separate 1.54" ST7789 over SPI | Reverse TFT Feather (screen built in) | ❌ about 12 extra wires |
| Wiring | STEMMA QT for CO2; Dupont + mini breadboard for the rest | all STEMMA QT, plus one JST for the LEDs | ⚠️ breadboard inside a wrist case |
| Power | power bank over USB, low-current mode tip | power bank over USB | ✅ (tip is a bonus) |
| LEDs | WS2812 8-stick + printed diffuser, worst of CO2/PM | NeoPixel stick, PM only | ✅+ |
| Case | PETG body, lid, diffuser, BOOT push-pin, desk stand, Velcro strap, foam airflow gasket | frame, shell, back cover, bracket, feet, band | ✅+ (not yet generated: the scene/CAD stage failed) |
| Thresholds | not reached (guide stage failed) | 12 / 35 | n/a |

Takeaway: right sensors, weaker integration. The design should prefer all-in-one boards (built-in screen) and
STEMMA QT/I2C sensor variants when the user asks for "plug-in, no soldering".
