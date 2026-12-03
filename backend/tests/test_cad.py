import json
from pathlib import Path

import pytest

from forge.cad import runner
from forge.cad.runner import cad_available, run_cad
from forge.cad.validate import validate_script
from forge.llm import StageSkipped

FIXTURE = Path(__file__).resolve().parent.parent / "forge" / "fixtures" / "plant_waterer" / "cad.json"


def fixture_script() -> str:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["script"]


def test_validator_accepts_fixture_script():
    assert validate_script(fixture_script()) == []


def test_validator_rejects_os_import():
    errs = validate_script("import os\ndef build():\n    return None\n")
    assert errs and any("os" in e for e in errs)


def test_validator_rejects_from_import():
    assert validate_script("from subprocess import run\ndef build():\n    pass\n")


def test_validator_rejects_open_call():
    assert any("open" in e for e in validate_script("def build():\n    open('x', 'w')\n"))


def test_validator_rejects_dunder_attr():
    errs = validate_script("def build():\n    return ().__class__\n")
    assert any("__class__" in e for e in errs)


def test_validator_rejects_dunder_import_and_getattr():
    assert validate_script("def build():\n    __import__('os')\n")
    assert validate_script("def build():\n    getattr(1, 'x')\n")


def test_validator_requires_build():
    assert any("build" in e for e in validate_script("x = 1\n"))


def test_validator_reports_syntax_error():
    assert any("syntax" in e.lower() for e in validate_script("def build(:\n"))


async def test_run_cad_rejects_invalid_script(tmp_path):
    if not cad_available():
        pytest.skip("build123d not installed")
    res = await run_cad("import os\ndef build():\n    pass\n", tmp_path)
    assert not res.ok and "os" in res.error


async def test_run_cad_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "cad_available", lambda: False)
    with pytest.raises(StageSkipped, match="cad extra"):
        await run_cad(fixture_script(), tmp_path)


@pytest.mark.skipif(not cad_available(), reason="build123d not installed")
async def test_run_cad_fixture_produces_files(tmp_path):
    res = await run_cad(fixture_script(), tmp_path)
    assert res.ok, res.error
    assert res.stl_path.stat().st_size > 1000
    assert res.glb_path.read_bytes()[:4] == b"glTF"


@pytest.mark.skipif(not cad_available(), reason="build123d not installed")
async def test_run_cad_reports_runtime_error(tmp_path):
    res = await run_cad("from build123d import *\ndef build():\n    raise ValueError('boom')\n", tmp_path)
    assert not res.ok and "boom" in res.error
