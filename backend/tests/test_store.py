import pytest

from forge.models import Inventory, InventoryItem, new_project
from forge.store import Store


def test_save_load_roundtrip(tmp_path):
    s = Store(tmp_path)
    p = new_project("a thing", mock=True)
    s.save(p)
    assert s.load(p.id) == p


def test_load_missing_raises_keyerror(tmp_path):
    with pytest.raises(KeyError):
        Store(tmp_path).load("nope")


def test_list_newest_first(tmp_path):
    s = Store(tmp_path)
    a = new_project("first", mock=True)
    b = new_project("second", mock=True)
    b.created_at = a.created_at.replace(year=a.created_at.year + 1)
    s.save(a)
    s.save(b)
    assert [x.id for x in s.list()] == [b.id, a.id]


def test_inventory_default_empty_then_roundtrip(tmp_path):
    s = Store(tmp_path)
    assert s.load_inventory().items == []
    inv = Inventory(items=[InventoryItem(name="ESP32", qty=2, notes="spare")])
    s.save_inventory(inv)
    assert s.load_inventory() == inv


def test_cad_dir_created(tmp_path):
    s = Store(tmp_path)
    assert s.cad_dir("abc").is_dir()
