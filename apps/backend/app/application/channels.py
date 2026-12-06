from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Channel, Character, Project, Series


def list_channels(db: Session, include_archived: bool = False) -> list[Channel]:
    q = select(Channel).order_by(Channel.created_at)
    if not include_archived:
        q = q.where(Channel.archived_at.is_(None))
    return list(db.scalars(q))


def get_channel(db: Session, channel_id: str) -> Channel:
    ch = db.get(Channel, channel_id)
    if ch is None:
        raise NotFoundError("Channel not found")
    return ch


def create_channel(db: Session, data: dict) -> Channel:
    ch = Channel(**data)
    db.add(ch)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A channel with this name already exists") from exc
    return ch


def update_channel(db: Session, channel_id: str, data: dict) -> Channel:
    ch = get_channel(db, channel_id)
    for k, v in data.items():
        setattr(ch, k, v)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A channel with this name already exists") from exc
    return ch


def delete_channel(db: Session, channel_id: str) -> None:
    ch = get_channel(db, channel_id)
    if db.scalar(select(Project.id).where(Project.channel_id == channel_id).limit(1)):
        raise ConflictError("Channel still has projects; delete them first")
    if db.scalar(select(Series.id).where(Series.channel_id == channel_id).limit(1)) or db.scalar(
        select(Character.id).where(Character.channel_id == channel_id).limit(1)
    ):
        raise ConflictError("Channel has series/characters; archive it instead of deleting")
    db.delete(ch)
    db.commit()
