from pathlib import Path

import duckdb


def connect(temp_dir: Path, memory_limit: str = "200MB") -> duckdb.DuckDBPyConnection:
    """Ouvre DuckDB en mémoire, avec une RAM plafonnée et un débordement sur disque."""
    return duckdb.connect(
        config={"memory_limit": memory_limit, "threads": 1, "temp_directory": str(temp_dir)}
    )
