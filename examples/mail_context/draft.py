"""A local draft boundary for an app that knows the action and has separate fields."""
from dataclasses import dataclass

from experiment import payload, TEAMS


@dataclass(frozen=True)
class Draft:
    state: str
    team: str | None = None


def propose(action, latest, previous, attach, predict):
    """The source UI supplies the action. Never inspect a gold label or send mail."""
    if action not in ("new", "forward"):
        return Draft("check_action")
    if type(attach) is not bool:
        return Draft("check_scope")
    if action == "forward" and not attach:
        return Draft("request_previous")
    if action == "new" and attach:
        return Draft("check_scope")
    try:
        text = payload(latest, previous, attach)
    except ValueError:
        return Draft("incomplete")
    try:
        team = predict(text)
    except (ValueError, KeyError, OSError, RuntimeError, TypeError):
        return Draft("review")
    if team not in TEAMS:
        return Draft("review")
    return Draft("suggestion", team)
