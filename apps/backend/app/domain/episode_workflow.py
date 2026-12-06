"""Episode production workflow (pure logic)."""

STATUSES = [
    "idea",
    "brief",
    "script_draft",
    "script_approved",
    "storyboard",
    "assets",
    "production",
    "editing",
    "review",
    "completed",
    "published",
]
LABELS = {
    "idea": "Idea",
    "brief": "Brief",
    "script_draft": "Script Draft",
    "script_approved": "Script Approved",
    "storyboard": "Storyboard",
    "assets": "Assets",
    "production": "Production",
    "editing": "Editing",
    "review": "Review",
    "completed": "Completed",
    "published": "Published",
}


class TransitionError(ValueError):
    pass


def check_transition(
    current: str, target: str, *, premise: str, script: str, scene_count: int, export_status: str
) -> None:
    """Forward moves go one step at a time and must satisfy the gate; moving backwards is always allowed.

    Approval is always an explicit transition: nothing here (or anywhere) auto-approves a script.
    """
    if target not in STATUSES:
        raise TransitionError(f"Unknown status {target!r}")
    ci, ti = STATUSES.index(current), STATUSES.index(target)
    if ti == ci:
        raise TransitionError(f"Episode is already {LABELS[current]}")
    if ti < ci:
        return
    if ti != ci + 1:
        raise TransitionError(
            f"Cannot skip from {LABELS[current]} to {LABELS[target]}; next step is {LABELS[STATUSES[ci + 1]]}"
        )
    if target == "brief" and not premise.strip():
        raise TransitionError("A brief needs a premise")
    if target == "script_draft" and not premise.strip():
        raise TransitionError("A script draft needs a premise")
    if target == "script_approved" and (not script.strip() or scene_count < 1):
        raise TransitionError("Approving a script needs script text and at least one scene")
    if target == "completed" and export_status == "none":
        raise TransitionError("Mark the export as rendered/exported before completing")
    if target == "published" and export_status != "exported":
        raise TransitionError("Publishing needs export_status = exported")
