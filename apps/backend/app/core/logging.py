import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logging(level: str, log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(level.upper())
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not any(getattr(h, "_lacs", False) for h in root.handlers):
        console = logging.StreamHandler()
        console.setFormatter(fmt)
        console._lacs = True  # type: ignore[attr-defined]
        root.addHandler(console)
        file_h = RotatingFileHandler(log_dir / "backend.log", maxBytes=2_000_000, backupCount=3)
        file_h.setFormatter(fmt)
        file_h._lacs = True  # type: ignore[attr-defined]
        root.addHandler(file_h)
