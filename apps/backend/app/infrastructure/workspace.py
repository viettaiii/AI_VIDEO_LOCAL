"""Workspace storage: the only place that turns identifiers into filesystem paths."""

import re
import shutil
import uuid
from pathlib import Path

from app.core.errors import UnsafePathError

_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
ASSET_SUBDIRS = {"image": "images", "audio": "audio", "video": "videos"}


class Workspace:
    def __init__(self, root: Path):
        self.root = Path(root).expanduser().resolve()

    def ensure_layout(self) -> None:
        for sub in ("channels", "projects", "library", "logs"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _check_id(value: str) -> str:
        if not _UUID_RE.match(value):
            raise UnsafePathError("Invalid identifier")
        return value

    def resolve(self, relative: str) -> Path:
        """Resolve a workspace-relative path; must remain inside the workspace root."""
        if not relative or Path(relative).is_absolute():
            raise UnsafePathError("Path must be relative to the workspace")
        candidate = (self.root / relative).resolve()
        if not candidate.is_relative_to(self.root):
            raise UnsafePathError("Path escapes the workspace")
        return candidate

    def relative(self, absolute: Path) -> str:
        p = absolute.resolve()
        if not p.is_relative_to(self.root):
            raise UnsafePathError("Path escapes the workspace")
        return p.relative_to(self.root).as_posix()

    def project_dir(self, project_id: str) -> Path:
        d = self.root / "projects" / self._check_id(project_id)
        for sub in ("scenes", "images", "audio", "videos", "subtitles", "renders", "temp"):
            (d / sub).mkdir(parents=True, exist_ok=True)
        return d

    def new_asset_path(self, project_id: str, kind: str, suffix: str) -> Path:
        if kind not in ASSET_SUBDIRS:
            raise UnsafePathError("Unknown asset kind")
        suffix = suffix.lower()
        if not re.fullmatch(r"\.[a-z0-9]{1,8}", suffix):
            raise UnsafePathError("Invalid file extension")
        return self.project_dir(project_id) / ASSET_SUBDIRS[kind] / f"{uuid.uuid4().hex}{suffix}"

    def channel_references_dir(self, channel_id: str) -> Path:
        d = self.root / "channels" / self._check_id(channel_id) / "references"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def new_reference_path(self, channel_id: str, suffix: str) -> Path:
        suffix = suffix.lower()
        if not re.fullmatch(r"\.[a-z0-9]{1,8}", suffix):
            raise UnsafePathError("Invalid file extension")
        return self.channel_references_dir(channel_id) / f"{uuid.uuid4().hex}{suffix}"

    def render_output_path(self, project_id: str, task_id: str) -> Path:
        return self.project_dir(project_id) / "renders" / f"{self._check_id(task_id)}.mp4"

    def make_temp_dir(self, project_id: str, task_id: str) -> Path:
        d = self.project_dir(project_id) / "temp" / self._check_id(task_id)
        d.mkdir(parents=True, exist_ok=True)
        return d

    def delete_file(self, relative: str) -> None:
        self.resolve(relative).unlink(missing_ok=True)

    def delete_tree(self, path: Path) -> None:
        p = path.resolve()
        if not p.is_relative_to(self.root) or p == self.root:
            raise UnsafePathError("Refusing to delete outside workspace")
        shutil.rmtree(p, ignore_errors=True)

    def exists(self, relative: str) -> bool:
        try:
            return self.resolve(relative).is_file()
        except UnsafePathError:
            return False
