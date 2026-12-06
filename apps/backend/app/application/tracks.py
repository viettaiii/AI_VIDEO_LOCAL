"""Overlay (V2) and sound-effect (A3) tracks."""

from sqlalchemy.orm import Session

from app.application.projects import get_project
from app.core.errors import NotFoundError, ValidationFailed
from app.models import MediaAsset, Overlay, SoundEffect


def _asset(db: Session, project_id: str, asset_id: str, kind: str) -> None:
    a = db.get(MediaAsset, asset_id)
    if a is None or a.project_id != project_id or a.kind != kind:
        raise ValidationFailed(f"asset_id must be an existing {kind} asset of this project")


def _check_overlay(d: dict) -> None:
    if d["width"] < 1 or d["height"] < 1 or d["width"] > 7680 or d["height"] > 7680:
        raise ValidationFailed("Overlay width/height must be 1-7680")
    if d["start_seconds"] < 0:
        raise ValidationFailed("start_seconds must be >= 0")
    if d["end_seconds"] <= d["start_seconds"]:
        raise ValidationFailed("end_seconds must be greater than start_seconds")
    if not 0 <= d["opacity"] <= 1:
        raise ValidationFailed("opacity must be 0-1")


def _check_sfx(d: dict) -> None:
    if d["start_seconds"] < 0:
        raise ValidationFailed("start_seconds must be >= 0")
    if d["duration_seconds"] is not None and d["duration_seconds"] <= 0:
        raise ValidationFailed("duration_seconds must be positive")
    if not 0 <= d["volume"] <= 4:
        raise ValidationFailed("volume must be 0-4")


def _get(db: Session, model, project_id: str, item_id: str):  # noqa: ANN001
    item = db.get(model, item_id)
    if item is None or item.project_id != project_id:
        raise NotFoundError("Item not found")
    return item


def _merge(item, data: dict, fields: tuple[str, ...]) -> dict:  # noqa: ANN001
    merged = {f: getattr(item, f) for f in fields}
    merged.update(data)
    return merged


OVERLAY_FIELDS = ("x", "y", "width", "height", "start_seconds", "end_seconds", "opacity")
SFX_FIELDS = ("start_seconds", "duration_seconds", "volume")


def create_overlay(db: Session, project_id: str, data: dict) -> Overlay:
    get_project(db, project_id)
    _asset(db, project_id, data["asset_id"], "image")
    _check_overlay(data)
    o = Overlay(project_id=project_id, **data)
    db.add(o)
    db.commit()
    return o


def update_overlay(db: Session, project_id: str, overlay_id: str, data: dict) -> Overlay:
    o = _get(db, Overlay, project_id, overlay_id)
    if "asset_id" in data:
        _asset(db, project_id, data["asset_id"], "image")
    _check_overlay(_merge(o, data, OVERLAY_FIELDS))
    for k, v in data.items():
        setattr(o, k, v)
    db.commit()
    return o


def delete_overlay(db: Session, project_id: str, overlay_id: str) -> None:
    db.delete(_get(db, Overlay, project_id, overlay_id))
    db.commit()


def create_sfx(db: Session, project_id: str, data: dict) -> SoundEffect:
    get_project(db, project_id)
    _asset(db, project_id, data["asset_id"], "audio")
    _check_sfx(data)
    e = SoundEffect(project_id=project_id, **data)
    db.add(e)
    db.commit()
    return e


def update_sfx(db: Session, project_id: str, sfx_id: str, data: dict) -> SoundEffect:
    e = _get(db, SoundEffect, project_id, sfx_id)
    if "asset_id" in data:
        _asset(db, project_id, data["asset_id"], "audio")
    _check_sfx(_merge(e, data, SFX_FIELDS))
    for k, v in data.items():
        setattr(e, k, v)
    db.commit()
    return e


def delete_sfx(db: Session, project_id: str, sfx_id: str) -> None:
    db.delete(_get(db, SoundEffect, project_id, sfx_id))
    db.commit()
