"""Own build123d hobby part library (B tier). Each `<key>.py` exposes `build() -> Compound`.

Modelling frame: CAD X = width, Y = depth, Z = height; PCBs lie in XY, components on +Z.
"""
from __future__ import annotations

import importlib
from pathlib import Path

from ..convert import ConvertResult, convert_shape_to_glb

LIBRARY_KEYS: tuple[str, ...] = (
    "esp32_devkitc_v4", "arduino_uno_r3", "arduino_nano", "breadboard_half", "breadboard_full",
    "servo_sg90", "stepper_28byj48", "driver_uln2003", "ultrasonic_hcsr04", "relay_module_1ch",
    "soil_capacitive_v12", "pump_mini_dc", "dht22", "oled_096_i2c", "epaper_29_module",
    "tp4056_board", "buck_lm2596", "cell_18650", "battery_9v", "plant_pot", "water_tank",
    "xiao_esp32c3", "gy302_bh1750", "epaper_154_module",
)


def build_library_model(key: str, dst: Path) -> ConvertResult:
    if key not in LIBRARY_KEYS:
        raise KeyError(key)
    shape = importlib.import_module(f"{__name__}.{key}").build()
    return convert_shape_to_glb(shape, Path(dst))
