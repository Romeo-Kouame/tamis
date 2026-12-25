"""Journal en JSON : identifiants et durées seulement, jamais de données ni de clés."""

import json
import logging
import sys
import traceback
from typing import Any


class JsonLines(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = {"time": self.formatTime(record), "level": record.levelname.lower()}
        line |= {"event": record.getMessage(), **getattr(record, "extra_fields", {})}
        return json.dumps(line, ensure_ascii=False)


def setup() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLines())
    logger = logging.getLogger("tamis")
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False


def write(logger: logging.Logger, event: str, **fields: Any) -> None:
    logger.info(event, extra={"extra_fields": fields})


def log_failure(logger: logging.Logger, error: BaseException, **fields: Any) -> None:
    logger.error("erreur", extra={"extra_fields": {**fields, **describe(error)}})


def describe(error: BaseException) -> dict[str, Any]:
    """Type et emplacement. Le message est omis : il pourrait citer une valeur du fichier."""
    frames = traceback.extract_tb(error.__traceback__)[-6:]
    return {
        "type": type(error).__name__,
        "at": [f"{f.filename.replace('\\', '/').split('/')[-1]}:{f.lineno}" for f in frames],
    }
