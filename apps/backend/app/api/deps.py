from collections.abc import Iterator

from fastapi import Request
from sqlalchemy.orm import Session

from app.infrastructure.ffmpeg import FFmpegAdapter
from app.infrastructure.task_runner import TaskRunner
from app.infrastructure.workspace import Workspace


def get_db(request: Request) -> Iterator[Session]:
    db = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def get_workspace(request: Request) -> Workspace:
    return request.app.state.workspace


def get_ffmpeg(request: Request) -> FFmpegAdapter:
    return request.app.state.ffmpeg


def get_runner(request: Request) -> TaskRunner:
    return request.app.state.runner
