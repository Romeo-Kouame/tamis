from pathlib import Path

import duckdb


def connect(temp_dir: Path, memory_limit: str = "200MB") -> duckdb.DuckDBPyConnection:
    """Ouvre DuckDB en mémoire, avec une RAM plafonnée et un débordement sur disque."""
    return duckdb.connect(
        config={
            "memory_limit": memory_limit,
            "threads": 1,
            "temp_directory": str(temp_dir),
            "autoinstall_known_extensions": False,
            "autoload_known_extensions": False,
        }
    )


def lock(db: duckdb.DuckDBPyConnection) -> None:
    """Coupe l'accès aux fichiers et au réseau. À appeler une fois les données chargées."""
    db.execute("SET enable_external_access = false")
    db.execute("SET lock_configuration = true")
