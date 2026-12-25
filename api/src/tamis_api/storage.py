"""Fichiers des tâches : un dossier du PC en local, un bucket S3 en ligne."""

import shutil
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from uuid import UUID

from tamis_api.config import Settings

CHUNK = 256 * 1024


class Missing(Exception):
    """Ce fichier n'existe pas (encore)."""


class Storage(Protocol):
    def put(self, job: UUID, name: str, source: Path) -> None: ...
    def fetch(self, job: UUID, name: str, target: Path) -> None: ...
    def open(self, job: UUID, name: str) -> tuple[int, Iterator[bytes]]: ...
    def delete(self, job: UUID) -> None: ...
    def folders(self) -> dict[UUID, datetime]:
        """Chaque tâche qui a des fichiers, et la date du plus récent."""
        ...

    def save_backup(self, name: str, content: bytes) -> None: ...
    def backups(self) -> list[str]:
        """Noms triés : ils commencent par la date."""
        ...

    def read_backup(self, name: str) -> bytes: ...
    def delete_backup(self, name: str) -> None: ...


def read(storage: Storage, job: UUID, name: str) -> bytes:
    return b"".join(storage.open(job, name)[1])


def _note(found: dict[UUID, datetime], name: str, changed: datetime) -> None:
    try:
        job = UUID(name)
    except ValueError:  # pas un dossier de tâche : on n'y touche pas
        return
    found[job] = max(changed, found.get(job, changed))


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self._root = root / "jobs"
        self._backups = root / "sauvegardes"

    def _path(self, job: UUID, name: str) -> Path:
        return self._root / str(job) / name

    def put(self, job: UUID, name: str, source: Path) -> None:
        target = self._path(job, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".partiel")
        shutil.copyfile(source, partial)
        partial.replace(target)

    def fetch(self, job: UUID, name: str, target: Path) -> None:
        try:
            shutil.copyfile(self._path(job, name), target)
        except FileNotFoundError:
            raise Missing(name) from None

    def open(self, job: UUID, name: str) -> tuple[int, Iterator[bytes]]:
        try:
            file = self._path(job, name).open("rb")
        except FileNotFoundError:
            raise Missing(name) from None

        def chunks() -> Iterator[bytes]:
            with file:
                while chunk := file.read(CHUNK):
                    yield chunk

        return self._path(job, name).stat().st_size, chunks()

    def delete(self, job: UUID) -> None:
        folder = self._root / str(job)
        if folder.exists():
            shutil.rmtree(folder)

    def folders(self) -> dict[UUID, datetime]:
        found: dict[UUID, datetime] = {}
        for file in self._root.glob("*/*"):
            _note(found, file.parent.name, datetime.fromtimestamp(file.stat().st_mtime, UTC))
        return found

    def save_backup(self, name: str, content: bytes) -> None:
        self._backups.mkdir(parents=True, exist_ok=True)
        (self._backups / name).write_bytes(content)

    def backups(self) -> list[str]:
        return sorted(file.name for file in self._backups.glob("*"))

    def read_backup(self, name: str) -> bytes:
        return (self._backups / name).read_bytes()

    def delete_backup(self, name: str) -> None:
        (self._backups / name).unlink()


class S3Storage:
    def __init__(self, s3: dict[str, str]) -> None:
        # Chargé seulement en ligne : cette bibliothèque est lourde.
        import boto3
        from boto3.s3.transfer import TransferConfig
        from botocore.config import Config
        from botocore.exceptions import ClientError

        self._error = ClientError
        self._bucket = s3["bucket"]
        self._one_thread = TransferConfig(use_threads=False)
        self._s3 = boto3.client(
            "s3",
            endpoint_url=s3["endpoint"],
            aws_access_key_id=s3["access_key"],
            aws_secret_access_key=s3["secret_key"],
            region_name="auto",
            config=Config(
                s3={"addressing_style": "virtual"},
                connect_timeout=10,
                read_timeout=30,
                retries={"mode": "standard", "max_attempts": 3},
            ),
        )

    def put(self, job: UUID, name: str, source: Path) -> None:
        self._s3.upload_file(
            str(source), self._bucket, f"jobs/{job}/{name}", Config=self._one_thread
        )

    def fetch(self, job: UUID, name: str, target: Path) -> None:
        with target.open("wb") as file:
            for chunk in self.open(job, name)[1]:
                file.write(chunk)

    def open(self, job: UUID, name: str) -> tuple[int, Iterator[bytes]]:
        try:
            found = self._s3.get_object(Bucket=self._bucket, Key=f"jobs/{job}/{name}")
        except self._error as error:
            if error.response["Error"]["Code"] in ("NoSuchKey", "404"):
                raise Missing(name) from None
            raise
        return found["ContentLength"], found["Body"].iter_chunks(CHUNK)

    def delete(self, job: UUID) -> None:
        # Le préfixe finit par « / » et contient l'UUID entier : une seule tâche est visée.
        pages = self._s3.get_paginator("list_objects_v2")
        for page in pages.paginate(Bucket=self._bucket, Prefix=f"jobs/{job}/"):
            for item in page.get("Contents", []):
                self._s3.delete_object(Bucket=self._bucket, Key=item["Key"])

    def folders(self) -> dict[UUID, datetime]:
        found: dict[UUID, datetime] = {}
        pages = self._s3.get_paginator("list_objects_v2")
        for page in pages.paginate(Bucket=self._bucket, Prefix="jobs/"):
            for item in page.get("Contents", []):
                _note(found, item["Key"].split("/")[1], item["LastModified"])
        return found

    def save_backup(self, name: str, content: bytes) -> None:
        self._s3.put_object(Bucket=self._bucket, Key=f"sauvegardes/{name}", Body=content)

    def backups(self) -> list[str]:
        pages = self._s3.get_paginator("list_objects_v2")
        return sorted(
            item["Key"].split("/", 1)[1]
            for page in pages.paginate(Bucket=self._bucket, Prefix="sauvegardes/")
            for item in page.get("Contents", [])
        )

    def read_backup(self, name: str) -> bytes:
        return self._s3.get_object(Bucket=self._bucket, Key=f"sauvegardes/{name}")["Body"].read()

    def delete_backup(self, name: str) -> None:
        self._s3.delete_object(Bucket=self._bucket, Key=f"sauvegardes/{name}")


def open_storage(settings: Settings) -> Storage:
    return S3Storage(settings.s3) if settings.s3 else LocalStorage(settings.storage_path)
