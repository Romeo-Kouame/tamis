from pathlib import Path

from tamis_engine.database import connect


def test_connect_applies_limits(tmp_path: Path) -> None:
    with connect(tmp_path, memory_limit="100MB") as db:
        row = db.execute(
            "SELECT current_setting('threads'), current_setting('memory_limit'),"
            " current_setting('temp_directory')"
        ).fetchone()
    assert row is not None
    threads, memory, temp = row
    assert threads == 1
    assert memory.startswith("95.")  # 100 Mo exprimés en MiB
    assert Path(temp) == tmp_path
