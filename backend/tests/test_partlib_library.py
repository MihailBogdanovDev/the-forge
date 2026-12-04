import time
from pathlib import Path

import pytest

pytest.importorskip("build123d")

from forge.models import PART_MODEL_KEYS  # noqa: E402
from forge.partlib.catalog import load_catalog  # noqa: E402
from forge.partlib.library import LIBRARY_KEYS, build_library_model  # noqa: E402

LIB_ENTRIES = [e for e in load_catalog() if e.tier == "library"]

TWINS = [
    "esp32_devkit", "arduino_uno", "arduino_nano", "breadboard_half", "servo_sg90", "relay_module",
    "soil_sensor_capacitive", "pump_submersible", "display_oled", "display_eink", "buck_converter",
    "battery_18650",
]


def test_library_keys_cover_catalog():
    assert {e.key for e in LIB_ENTRIES} == set(LIBRARY_KEYS)
    assert len(LIBRARY_KEYS) == 24


@pytest.mark.parametrize("entry", LIB_ENTRIES, ids=lambda e: e.key)
def test_every_library_entry_builds_and_matches_nominal_size_within_5pct(entry, tmp_path: Path):
    t0 = time.perf_counter()
    res = build_library_model(entry.key, tmp_path / f"{entry.key}.glb")
    assert time.perf_counter() - t0 < 10
    assert (tmp_path / f"{entry.key}.glb").stat().st_size > 0
    assert res.triangles > 0
    for got, want, axis in zip(res.bbox_mm, entry.size_mm, "WHD"):
        assert abs(got - want) <= 0.05 * want, f"{entry.key} {axis}: got {got:.1f}, nominal {want}"


def test_every_v2_partmodel_key_with_a_library_twin_is_mapped():
    mapped: set[str] = set()
    for e in LIB_ENTRIES:
        for m in e.models:
            assert m in PART_MODEL_KEYS, f"{e.key}: {m} is not a PartModel key"
            mapped.add(m)
    assert set(TWINS) <= mapped, set(TWINS) - mapped


def test_unknown_key_raises(tmp_path: Path):
    with pytest.raises(KeyError):
        build_library_model("no_such_part", tmp_path / "x.glb")
