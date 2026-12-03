from forge.models import STAGES, Project, new_project


def test_new_project_has_all_stages_pending():
    p = new_project("Smart plant watering station", mock=True)
    assert list(p.stages.keys()) == list(STAGES)
    assert all(s.state == "pending" for s in p.stages.values())
    assert p.status == "running"
    assert len(p.id) == 8
    assert p.mock is True


def test_title_truncated():
    p = new_project("x" * 200, mock=False)
    assert len(p.title) == 60


def test_project_roundtrip_json():
    p = new_project("hello", mock=False)
    assert Project.model_validate_json(p.model_dump_json()) == p
