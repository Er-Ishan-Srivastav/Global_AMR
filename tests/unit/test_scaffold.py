from pathlib import Path

from amr_platform.config import load_config, resolve_data_path


def test_project_scaffold_and_core_contracts_exist():
    root = Path(__file__).resolve().parents[2]
    assert (root / ".github" / "workflows" / "ci.yml").is_file()
    assert (root / "contracts" / "who_glass.schema.json").is_file()
    assert not (root / "src" / "amr_platform" / "serving" / "postgres.py").exists()


def test_shared_config_contains_memory_cap_and_post_cp2_flags():
    config = load_config()
    assert config["spark"]["spark.driver.memory"] == "4g"
    assert config["optional"]["forecasting_enabled"] is False
    assert config["optional"]["wastewater_enabled"] is False
    assert resolve_data_path(config, "gold").name == "gold"


def test_gitignore_blocks_python_cache_and_bytecode():
    root = Path(__file__).resolve().parents[2]
    ignore = (root / ".gitignore").read_text(encoding="utf-8")
    assert "__pycache__/" in ignore
    assert "**/__pycache__/" in ignore
    assert "*.py[cod]" in ignore
    assert ".pytest_cache/" in ignore
