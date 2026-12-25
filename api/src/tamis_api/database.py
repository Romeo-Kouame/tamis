"""Deux accès à PostgreSQL. Chaque bloc ouvre une connexion, fait une transaction, puis ferme.

Pas de connexions gardées ouvertes : elles empêcheraient la mise en veille de Railway et de Neon.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from tamis_api.config import Settings

Connection = psycopg.Connection[dict[str, Any]]


class Database:
    def __init__(self, settings: Settings) -> None:
        self._api = settings.database_api
        self._system = settings.database_system

    @contextmanager
    def client(self, client_id: UUID) -> Iterator[Connection]:
        """Au nom d'un client : la RLS ne montre que ses lignes."""
        with _open(self._api) as db:
            db.execute("SELECT set_config('app.client_id', %s, true)", [str(client_id)])
            yield db

    @contextmanager
    def system(self) -> Iterator[Connection]:
        """Authentification et file de tâches seulement : toutes les lignes sont visibles."""
        with _open(self._system) as db:
            yield db


def _open(url: str) -> Connection:
    return psycopg.connect(url, connect_timeout=15, prepare_threshold=None, row_factory=dict_row)
