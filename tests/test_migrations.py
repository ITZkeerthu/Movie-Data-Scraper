import importlib

import pytest
from sqlalchemy import create_engine, inspect

MODULES = ["src.scripts.run_migrations", "src.scripts.run_migrations_run"]


@pytest.mark.parametrize("module_name", MODULES)
def test_runner_applies_sql_files(module_name, tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    url = f"sqlite:///{db_file}"
    (tmp_path / "001_create.sql").write_text("CREATE TABLE a (id INTEGER PRIMARY KEY);")
    (tmp_path / "002_create.sql").write_text("CREATE TABLE b (id INTEGER PRIMARY KEY);")

    module = importlib.import_module(module_name)
    monkeypatch.setattr(module, "MIGRATIONS_DIR", str(tmp_path))
    if hasattr(module, "settings"):
        monkeypatch.setattr(module.settings, "DATABASE_URL", url)
    else:
        monkeypatch.setenv("DATABASE_URL", url)

    module.run_migrations()

    assert set(inspect(create_engine(url)).get_table_names()) == {"a", "b"}
