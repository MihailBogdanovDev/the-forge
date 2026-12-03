import os

from forge.env import load_env


def test_load_env_reads_file(tmp_path, monkeypatch):
    monkeypatch.delenv("FORGE_NO_DOTENV", raising=False)
    monkeypatch.delenv("FORGE_TEST_VALUE", raising=False)
    f = tmp_path / ".env"
    f.write_text("FORGE_TEST_VALUE=from-file\n")
    assert load_env(f) is True
    assert os.environ["FORGE_TEST_VALUE"] == "from-file"
    monkeypatch.delenv("FORGE_TEST_VALUE")


def test_shell_env_wins_over_file(tmp_path, monkeypatch):
    monkeypatch.delenv("FORGE_NO_DOTENV", raising=False)
    monkeypatch.setenv("FORGE_TEST_VALUE", "from-shell")
    f = tmp_path / ".env"
    f.write_text("FORGE_TEST_VALUE=from-file\n")
    load_env(f)
    assert os.environ["FORGE_TEST_VALUE"] == "from-shell"


def test_missing_file_is_fine(tmp_path, monkeypatch):
    monkeypatch.delenv("FORGE_NO_DOTENV", raising=False)
    assert load_env(tmp_path / "nope.env") is False


def test_opt_out(tmp_path, monkeypatch):
    monkeypatch.setenv("FORGE_NO_DOTENV", "1")
    monkeypatch.delenv("FORGE_TEST_VALUE", raising=False)
    f = tmp_path / ".env"
    f.write_text("FORGE_TEST_VALUE=from-file\n")
    assert load_env(f) is False
    assert "FORGE_TEST_VALUE" not in os.environ
