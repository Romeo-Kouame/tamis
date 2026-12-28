"""Réglages lus dans l'environnement. Voir .env.example."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Self


def _required(name: str) -> str:
    if not (value := os.environ.get(name, "").strip()):
        raise RuntimeError(f"Variable d'environnement manquante : {name}")
    return value


@dataclass(frozen=True)
class Settings:
    database_api: str = field(repr=False)
    database_system: str = field(repr=False)
    relay_secret: str = field(repr=False)
    ip_hash_secret: str = field(repr=False)
    web_origin: str
    mail_url: str = ""  # route du site qui envoie les e-mails ; vide : aucun e-mail
    maintenance_token: str = field(default="", repr=False)  # vide : purge et sauvegarde refusées
    backup_public_key: str = ""
    online: bool = False
    storage_path: Path = Path("data")
    s3: dict[str, str] | None = field(default=None, repr=False)
    retention_days: int | None = None  # None : rien n'expire
    ai_provider: str = ""  # groq, ollama, ou vide : textes standards
    ai_model: str = ""
    groq_key: str = field(default="", repr=False)
    ollama_url: str = "http://127.0.0.1:11434"
    ai_daily_calls: int = 90  # l'offre gratuite de Groq s'arrête à 100 appels et 200 000 jetons
    ai_daily_tokens: int = 180_000
    account_daily_jobs: int = 5  # par compte
    accounts_daily_jobs: int = 30  # tous comptes réunis : l'offre gratuite a ses limites
    job_seconds: int = 240  # avant la mise en veille possible de Railway

    @classmethod
    def from_env(cls) -> Self:
        online = os.environ.get("APP_ENV", "local") != "local"
        s3 = None
        if os.environ.get("STORAGE_BACKEND", "local") == "s3":
            s3 = {
                "bucket": _required("S3_BUCKET"),
                "endpoint": _required("S3_ENDPOINT"),
                "access_key": _required("S3_ACCESS_KEY"),
                "secret_key": _required("S3_SECRET_KEY"),
            }
        origin = os.environ.get("WEB_ORIGIN", "http://localhost:3000").rstrip("/")
        return cls(
            database_api=_required("DATABASE_URL_API"),
            database_system=_required("DATABASE_URL_SYSTEM"),
            relay_secret=_required("RELAY_SECRET"),
            ip_hash_secret=_required("IP_HASH_SECRET"),
            web_origin=origin,
            mail_url=f"{origin}/api/courrier",
            maintenance_token=os.environ.get("MAINTENANCE_TOKEN", "").strip(),
            backup_public_key=os.environ.get("BACKUP_PUBLIC_KEY", "").strip(),
            online=online,
            storage_path=Path(os.environ.get("STORAGE_PATH") or "data"),
            s3=s3,
            retention_days=7 if online else None,
            ai_provider=os.environ.get("LLM_PROVIDER", "").strip().lower(),
            ai_model=os.environ.get("LLM_MODEL", "").strip(),
            groq_key=os.environ.get("GROQ_API_KEY", "").strip(),
            ollama_url=os.environ.get("OLLAMA_URL") or cls.ollama_url,
        )
