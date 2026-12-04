import json
import re

import pytest

from forge.models import PART_MODEL_KEYS, ScenePart
from forge.partlib import catalog as cat
from forge.partlib import match
from forge.partlib.kicad_index import KicadIndex, kicad_raw_url
from forge.prompts import scene_system


def test_parse_cad_ref():
    p = match.parse_cad_ref
    assert p("catalog:esp32_devkitc_v4") == ("esp32_devkitc_v4", None, None)
    assert p("kicad:LED_THT/LED_D5.0mm") == (None, "LED_THT/LED_D5.0mm", None)
    assert p("kicad:LED_THT:LED_D5.0mm") == (None, "LED_THT:LED_D5.0mm", None)
    assert p("mpn:BH1750") == (None, None, "BH1750")
    assert p("  CATALOG: Foo ") == ("Foo", None, None)
    assert p("KiCad:A/B") == (None, "A/B", None)
    assert p("MPN:3405") == (None, None, "3405")
    assert p("BH1750") == (None, None, "BH1750")
    assert p("some garbage: here") == (None, None, "some garbage: here")
    assert p("catalog:") == (None, None, None) and p("kicad:") == (None, "", None)
    assert p("") == (None, None, None) and p(None) == (None, None, None)


def part(**kw):
    base = dict(id="p1", label="Part", size_mm=[10, 10, 10], position_mm=[0, 0, 0])
    base.update(kw)
    return ScenePart(**base)


@pytest.fixture(autouse=True)
def no_local_kicad(monkeypatch):
    for v in ("KICAD10", "KICAD9", "KICAD8", "KICAD7"):
        monkeypatch.delenv(f"{v}_3DMODEL_DIR", raising=False)
    monkeypatch.setattr(match, "local_kicad_dir", lambda: None)


def test_user_dropin_wins_case_insensitive(tmp_path):
    (tmp_path / "ESP32_DevKitC_V4.STP").write_bytes(b"x")
    (tmp_path / "other.step").write_bytes(b"x")
    p = part(cad="catalog:esp32_devkitc_v4")
    c = match.candidates(p, tmp_path)
    assert c[0].tier == "user" and c[0].source == "local"
    assert c[0].location.endswith("ESP32_DevKitC_V4.STP")
    assert any(x.tier == "library" for x in c)


def test_catalog_by_key_then_by_mpn_alias(tmp_path):
    c = match.candidates(part(cad="catalog:adafruit_huzzah32_feather"), tmp_path)
    assert c[0].tier == "vendor" and c[0].entry.key == "adafruit_huzzah32_feather"
    assert c[0].source == "url" and c[0].location.startswith("https://")
    c = match.candidates(part(cad="mpn:3405"), tmp_path)
    assert c[0].entry.key == "adafruit_huzzah32_feather"
    c = match.candidates(part(label="ESP32 Feather"), tmp_path)
    assert c[0].entry.key == "adafruit_huzzah32_feather"


def test_unknown_license_entry_skipped(tmp_path, monkeypatch):
    data = [
        {"key": "bad", "tier": "vendor", "title": "Bad", "aliases": ["badpart"], "mpns": [], "source_url": "https://x/y.step",
         "license": "unknown", "attribution": "a", "size_mm": [1, 1, 1]},
        {"key": "empty", "tier": "vendor", "title": "E", "aliases": [], "mpns": [], "source_url": "https://x/z.step",
         "license": "", "attribution": "a", "size_mm": [1, 1, 1]},
        {"key": "good", "tier": "vendor", "title": "Good", "aliases": [], "mpns": [], "source_url": "https://x/g.step",
         "license": "MIT", "attribution": "a", "size_mm": [1, 1, 1]},
    ]
    f = tmp_path / "cat.json"
    f.write_text(json.dumps(data))
    monkeypatch.setattr(cat, "CATALOG_PATH", f)
    cat.load_catalog.cache_clear()
    try:
        assert [e.key for e in cat.load_catalog()] == ["good"]
        assert match.candidates(part(label="badpart", cad="catalog:bad"), tmp_path / "u") == []
    finally:
        cat.load_catalog.cache_clear()


def test_kicad_exact_then_closest_same_lib_only(tmp_path):
    c = match.candidates(part(cad="kicad:LED_THT/LED_D5.0mm"), tmp_path)
    k = [x for x in c if x.tier == "kicad"]
    assert k and k[0].key == "LED_THT__LED_D5.0mm" and k[0].source == "url"
    assert k[0].location == kicad_raw_url("LED_THT", "LED_D5.0mm")
    c = match.candidates(part(cad="kicad:LED_THT:led_d5.0mm"), tmp_path)
    assert [x.key for x in c if x.tier == "kicad"] == ["LED_THT__LED_D5.0mm"]
    # close name, same lib: corrected
    c = match.candidates(part(cad="kicad:LED_THT/LED_D5.0 mm"), tmp_path)
    assert [x.key for x in c if x.tier == "kicad"] == ["LED_THT__LED_D5.0mm"]
    # same name in a different lib is NOT matched
    c = match.candidates(part(cad="kicad:Resistor_THT/LED_D5.0mm"), tmp_path)
    assert not [x for x in c if x.tier == "kicad"]
    assert KicadIndex.load().closest("Resistor_THT", "LED_D5.0mm") is None


def test_kicad_local_dir_preferred(tmp_path, monkeypatch):
    d = tmp_path / "k" / "LED_THT.3dshapes"
    d.mkdir(parents=True)
    (d / "LED_D5.0mm.step").write_bytes(b"x")
    monkeypatch.setattr(match, "local_kicad_dir", lambda: tmp_path / "k")
    c = match.candidates(part(cad="kicad:LED_THT/LED_D5.0mm"), tmp_path / "u")
    k = [x for x in c if x.tier == "kicad"][0]
    assert k.source == "local" and k.location.endswith("LED_D5.0mm.step")


def test_kicad_typo_below_cutoff_falls_through_no_raise(tmp_path):
    for hint in ("LED_THT/Zzzzzz", "Nope/Nope", "garbage", "", "/", "LED_THT/"):
        c = match.candidates(part(model="led_5mm", cad=f"kicad:{hint}"), tmp_path)
        assert not [x for x in c if x.tier == "kicad"]


def test_context_prop_goes_to_library_tier(tmp_path):
    (tmp_path / "plant_pot.step").write_bytes(b"x")
    p = part(model="plant_pot", is_context=True, label="Plant pot",
             cad="catalog:plant_pot")
    c = match.candidates(p, tmp_path)
    assert [x.tier for x in c] == ["library"]
    assert c[0].source == "script" and c[0].location == "plant_pot"


def test_library_by_v2_model_key(tmp_path):
    c = match.candidates(part(model="servo_sg90"), tmp_path)
    assert [(x.tier, x.location) for x in c] == [("library", "servo_sg90")]
    assert match.candidates(part(model="generic_box"), tmp_path) == []


def test_prompt_keys_lists_every_entry():
    text = cat.catalog_prompt_keys()
    entries = cat.load_catalog()
    assert len(text.splitlines()) == len(entries)
    for e in entries:
        assert f"{e.key} — {e.title}" in text
    tiers = [e.tier for e in entries]
    assert tiers == sorted(tiers, key=lambda t: t != "vendor")


def test_library_models_are_valid_partmodel_keys():
    lib = [e for e in cat.load_catalog() if e.tier == "library"]
    assert len(lib) == 24
    for e in lib:
        assert all(m in PART_MODEL_KEYS for m in e.models), e.key


def test_norm():
    assert match.norm("ESP32-DevKitC v4!") == "esp32devkitcv4"


def _real_index(monkeypatch=None):
    return KicadIndex.load()


def test_implicit_kicad_names_exist_in_shipped_index():
    idx = KicadIndex.load()
    assert idx.libs, "shipped KiCad index missing"
    for model, (lib, name) in match.IMPLICIT_KICAD.items():
        assert model in PART_MODEL_KEYS, model
        assert idx.exists(lib, name), f"{model}: {lib}/{name}"


def test_implicit_kicad_default_for_resistor_is_implicit(tmp_path):
    cs = match.candidates(part(model="resistor"), tmp_path)
    k = [c for c in cs if c.tier == "kicad"]
    assert len(k) == 1 and k[0].implicit is True and k[0].key.startswith("Resistor_THT__R_Axial")


def test_explicit_kicad_hint_not_implicit_and_suppresses_default(tmp_path):
    idx = KicadIndex.load()
    cs = match.candidates(part(model="resistor", cad="kicad:LED_THT/LED_D5.0mm"), tmp_path)
    k = [c for c in cs if c.tier == "kicad"]
    assert len(k) == 1 and k[0].implicit is False and k[0].key == "LED_THT__LED_D5.0mm"
    assert idx.exists("LED_THT", "LED_D5.0mm")


def test_implicit_flags_by_source(tmp_path):
    (tmp_path / "myled.step").write_bytes(b"x")
    u = match.candidates(part(model="led_5mm", cad="mpn:myled"), tmp_path)
    assert u[0].tier == "user" and u[0].implicit is False
    v = match.candidates(part(cad="catalog:adafruit_lipo_500mah"), tmp_path)
    assert v[0].tier == "vendor" and not v[0].implicit
    v = match.candidates(part(model="lipo_pouch"), tmp_path)
    assert v[0].tier == "vendor" and v[0].key == "adafruit_lipo_500mah" and v[0].implicit
    lib = match.candidates(part(model="display_eink"), tmp_path)
    assert lib[-1].tier == "library" and lib[-1].implicit
    lib = match.candidates(part(cad="catalog:epaper_29_module"), tmp_path)
    assert lib[-1].tier == "library" and not lib[-1].implicit


@pytest.mark.parametrize("kw,key", [
    (dict(label="XIAO ESP32C3", model="generic_mcu_board"), "xiao_esp32c3"),
    (dict(label="Seeed Studio XIAO ESP32-C3 board", model="generic_mcu_board"), "xiao_esp32c3"),
    (dict(label="BH1750 light sensor", model="sensor_module"), "gy302_bh1750"),
    (dict(label="1.54in e-paper", model="generic_board"), "epaper_154_module"),
])
def test_library_by_label_is_implicit(tmp_path, kw, key):
    lib = [c for c in match.candidates(part(**kw), tmp_path) if c.tier == "library"]
    assert lib and lib[0].key == key and lib[0].implicit


@pytest.mark.parametrize("cad,key", [
    ("mpn:BH1750", "gy302_bh1750"),
    ("mpn:GY-302", "gy302_bh1750"),
    ("mpn:113991054", "xiao_esp32c3"),
    ("catalog:epaper_154_module", "epaper_154_module"),
])
def test_library_by_cad_hint_is_explicit(tmp_path, cad, key):
    lib = [c for c in match.candidates(part(label="Thing", cad=cad), tmp_path) if c.tier == "library"]
    assert lib and lib[0].key == key and not lib[0].implicit


def test_display_eink_offers_both_panel_sizes(tmp_path):
    cs = match.candidates(part(label="E-paper", model="display_eink"), tmp_path)
    assert [c.key for c in cs] == ["epaper_29_module", "epaper_154_module"]


@pytest.mark.parametrize("label,key", [
    ("Slide switch", "Button_Switch_THT__SW_Slide_SPDT_Straight_CK_OS102011MS2Q"),
    ("Mini SPDT slide-switch", "Button_Switch_THT__SW_Slide_SPDT_Straight_CK_OS102011MS2Q"),
    ("100nF capacitor", "Capacitor_THT__C_Disc_D3.0mm_W1.6mm_P2.50mm"),
    ("Ceramic cap 0.1 uF", "Capacitor_THT__C_Disc_D3.0mm_W1.6mm_P2.50mm"),
])
def test_implicit_kicad_by_label(tmp_path, label, key):
    k = [c for c in match.candidates(part(label=label, model="generic_box"), tmp_path) if c.tier == "kicad"]
    assert [c.key for c in k] == [key] and k[0].implicit


@pytest.mark.parametrize("kw", [
    dict(label="100uF capacitor", model="generic_box"),
    dict(label="100nF capacitor", model="generic_box", cad="kicad:"),
    dict(label="Sensor board with 100nF", model="sensor_module"),
    dict(label="DIP slide switch", model="generic_box"),
    dict(label="Switch plate", model="generic_board"),
])
def test_implicit_kicad_by_label_stays_narrow(tmp_path, kw):
    assert not [c for c in match.candidates(part(**kw), tmp_path) if c.tier == "kicad"]


def test_label_rule_names_exist_in_shipped_index():
    idx = KicadIndex.load()
    assert match.LABEL_KICAD
    for _, lib, name in match.LABEL_KICAD:
        assert idx.exists(lib, name), f"{lib}/{name}"


def test_scene_prompt_asks_for_cad_and_its_examples_resolve():
    text = scene_system(cat.catalog_prompt_keys())
    assert "Set `cad` on every" in text
    idx = KicadIndex.load()
    kicad = re.findall(r"kicad:([A-Za-z0-9_]+)/([A-Za-z0-9_.,+-]*[A-Za-z0-9_+-])", text)
    assert len(kicad) >= 5
    for lib, name in kicad:
        assert idx.exists(lib, name), f"{lib}/{name}"
    keys = {e.key for e in cat.load_catalog()}
    for key in re.findall(r"catalog:([a-z0-9_]+)", text):
        assert key in keys, key
