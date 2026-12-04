"""Pure operations for errands, schedules and star transactions."""

from datetime import date, timedelta
from typing import Any, cast
from uuid import uuid4

import voluptuous as vol

from homeassistant.helpers import config_validation as cv

_NAME = vol.All(str, vol.Strip, vol.Length(min=1, max=200))
_ID = vol.All(str, vol.Length(min=1, max=64))
_STARS = vol.All(int, vol.Range(min=1, max=1000000))
_DATE = vol.Any(None, vol.All(str, vol.Match(r"^\d{4}-\d{2}-\d{2}$")))
ICON = vol.Any(None, vol.All(str, vol.Length(min=3, max=255), cv.icon))
_SCHEDULE = vol.Schema(
    {
        vol.Required("kind"): vol.In(("once", "daily", "weekly")),
        vol.Required("weekdays"): [vol.All(int, vol.Range(min=0, max=6))],
    }
)
_TASK_FIELDS = {
    vol.Required("name"): _NAME,
    vol.Required("stars"): _STARS,
    vol.Optional("icon"): ICON,
}

COMMAND_SCHEMAS = {
    "save_template": vol.Schema({vol.Optional("id"): _ID, **_TASK_FIELDS}),
    "delete_template": vol.Schema({vol.Required("id"): _ID}),
    "save_reward": vol.Schema({vol.Optional("id"): _ID, **_TASK_FIELDS}),
    "delete_reward": vol.Schema({vol.Required("id"): _ID}),
    "redeem_reward": vol.Schema(
        {
            vol.Required("person_id"): _ID,
            vol.Required("reward_id"): _ID,
            vol.Optional("confirm_negative", default=False): bool,
        }
    ),
    "fulfill_reward": vol.Schema({vol.Required("id"): _ID}),
    "cancel_reward": vol.Schema({vol.Required("id"): _ID}),
    "assign": vol.Schema(
        {
            **_TASK_FIELDS,
            vol.Required("person_ids"): vol.All([_ID], vol.Length(min=1)),
            vol.Required("schedule"): _SCHEDULE,
            vol.Optional("due_date", default=None): _DATE,
        }
    ),
    "edit_assignment": vol.Schema(
        {
            vol.Required("id"): _ID,
            **_TASK_FIELDS,
            vol.Required("schedule"): _SCHEDULE,
            vol.Optional("due_date", default=None): _DATE,
        }
    ),
    "delete_assignment": vol.Schema({vol.Required("id"): _ID}),
    "complete": vol.Schema({vol.Required("id"): _ID}),
    "approve": vol.Schema({vol.Required("id"): _ID}),
    "undo_completion": vol.Schema({vol.Required("id"): _ID}),
    "deduct": vol.Schema(
        {
            vol.Required("person_id"): _ID,
            vol.Required("stars"): _STARS,
            vol.Required("reason"): _NAME,
            vol.Optional("confirm_negative", default=False): bool,
        }
    ),
    "undo_deduction": vol.Schema({vol.Required("id"): _ID}),
}


def _find(items: list[dict[str, Any]], item_id: str) -> dict[str, Any]:
    item = next((item for item in items if item["id"] == item_id), None)
    if item is None:
        raise ValueError("Item not found.")
    return item


def validate_schedule(schedule: dict[str, Any], due_date: str | None) -> None:
    """Validate recurrence and optional due date together."""
    weekdays = schedule["weekdays"]
    if len(set(weekdays)) != len(weekdays):
        raise ValueError("Weekdays must not contain duplicates.")
    if (schedule["kind"] == "weekly") != bool(weekdays):
        raise ValueError("Choose weekdays only for a weekly schedule.")
    if schedule["kind"] != "once" and due_date is not None:
        raise ValueError("Due dates apply only to one-off errands.")
    if due_date is not None:
        date.fromisoformat(due_date)


def _transaction(
    state: dict[str, Any], person_id: str, amount: int, kind: str, reference: str, reason: str, now: str
) -> None:
    state["transactions"].append(
        {
            "id": uuid4().hex,
            "person_id": person_id,
            "amount": amount,
            "kind": kind,
            "reference": reference,
            "reason": reason,
            "created_at": now,
        }
    )


def _require_negative_balance_confirmation(state: dict[str, Any], person_id: str, stars: int, confirmed: bool) -> None:
    balance = sum(item["amount"] for item in state["transactions"] if item["person_id"] == person_id)
    resulting_balance = balance - stars
    if resulting_balance < 0 and not confirmed:
        raise ValueError(f"Confirmation required: this would leave a balance of {resulting_balance} stars.")


def _occurrence(assignment: dict[str, Any], day: str | None) -> dict[str, Any]:
    return {
        "id": uuid4().hex,
        "assignment_id": assignment["id"],
        "person_id": assignment["person_id"],
        "name": assignment["name"],
        "stars": assignment["stars"],
        "icon": assignment.get("icon"),
        "day": day,
        "status": "open",
    }


def reconcile(state: dict[str, Any], today: date) -> bool:
    """Replace missed occurrences and create current scheduled occurrences."""
    changed = False
    today_str = today.isoformat()
    for assignment in state["assignments"]:
        if not assignment["active"] or assignment["schedule"]["kind"] == "once":
            continue
        occurrences = [item for item in state["occurrences"] if item["assignment_id"] == assignment["id"]]
        schedule = assignment["schedule"]
        if schedule["kind"] == "daily":
            latest = today_str
        else:
            offset = min((today.weekday() - day) % 7 for day in schedule["weekdays"])
            latest = (today - timedelta(days=offset)).isoformat()
        if latest >= assignment["start_date"]:
            for item in occurrences:
                if item["status"] == "open" and item["day"] < latest:
                    item["status"] = "missed"
                    changed = True
            if not any(item["day"] == latest and item["status"] != "cancelled" for item in occurrences):
                state["occurrences"].append(_occurrence(assignment, latest))
                changed = True
    return changed


def _update_completion(state: dict[str, Any], command: str, item_id: str, today: date, now: str) -> None:
    item = _find(state["occurrences"], item_id)
    person = _find(state["people"], item["person_id"])
    if command == "complete":
        if item["status"] != "open":
            raise ValueError("Errand is not open.")
        item["status"] = "pending" if person["approval_required"] else "completed"
    elif command == "approve":
        if item["status"] != "pending":
            raise ValueError("Errand is not awaiting confirmation.")
        item["status"] = "completed"
    else:
        if item["status"] not in ("pending", "completed"):
            raise ValueError("Errand has not been completed.")
        if item["status"] == "completed":
            _transaction(state, item["person_id"], -item["stars"], "reversal", item["id"], item["name"], now)
        assignment = _find(state["assignments"], item["assignment_id"])
        item["status"] = "open" if assignment["active"] else "cancelled"
        reconcile(state, today)
        return
    if item["status"] == "completed":
        _transaction(state, item["person_id"], item["stars"], "award", item["id"], item["name"], now)


def _apply_reward(state: dict[str, Any], command: str, args: dict[str, Any], now: str) -> None:
    if command == "save_reward":
        reward = _find(state["rewards"], args["id"]) if "id" in args else {"id": uuid4().hex}
        reward.update(name=args["name"], stars=args["stars"])
        if "icon" in args:
            reward["icon"] = args["icon"]
        if "id" not in args:
            state["rewards"].append(reward)
    elif command == "delete_reward":
        state["rewards"].remove(_find(state["rewards"], args["id"]))
    else:
        person_id = args["person_id"]
        _find(state["people"], person_id)
        reward = _find(state["rewards"], args["reward_id"])
        _require_negative_balance_confirmation(
            state,
            person_id,
            reward["stars"],
            args["confirm_negative"],
        )
        request_id = uuid4().hex
        state["reward_requests"].append(
            {
                "id": request_id,
                "person_id": person_id,
                "reward_id": reward["id"],
                "name": reward["name"],
                "stars": reward["stars"],
                "icon": reward.get("icon"),
                "status": "pending",
                "requested_at": now,
                "resolved_at": None,
            }
        )
        _transaction(state, person_id, -reward["stars"], "reward_deduction", request_id, reward["name"], now)


def _update_reward_request(state: dict[str, Any], command: str, item_id: str, now: str) -> None:
    request = _find(state["reward_requests"], item_id)
    if request["status"] != "pending":
        raise ValueError("Reward request is no longer pending.")
    if command == "fulfill_reward":
        request["status"] = "fulfilled"
        request["resolved_at"] = now
        return
    request["status"] = "cancelled"
    request["resolved_at"] = now
    _transaction(
        state,
        request["person_id"],
        request["stars"],
        "reward_refund",
        request["id"],
        request["name"],
        now,
    )


def _apply_template(state: dict[str, Any], command: str, args: dict[str, Any]) -> None:
    if command == "delete_template":
        state["templates"].remove(_find(state["templates"], args["id"]))
        return
    template = _find(state["templates"], args["id"]) if "id" in args else {"id": uuid4().hex}
    template.update(name=args["name"], stars=args["stars"])
    if "icon" in args:
        template["icon"] = args["icon"]
    if "id" not in args:
        state["templates"].append(template)


def apply_command(state: dict[str, Any], command: str, raw: dict[str, Any], today: date, now: str) -> None:
    """Validate and apply one operation to an isolated state copy."""
    if command not in COMMAND_SCHEMAS:
        raise ValueError("Unknown errands operation.")
    args: dict[str, Any] = cast("dict[str, Any]", COMMAND_SCHEMAS[command](raw))
    if command in ("save_template", "delete_template"):
        _apply_template(state, command, args)
    elif command in ("save_reward", "delete_reward", "redeem_reward"):
        _apply_reward(state, command, args, now)
    elif command in ("fulfill_reward", "cancel_reward"):
        _update_reward_request(state, command, args["id"], now)
    elif command == "assign":
        validate_schedule(args["schedule"], args["due_date"])
        if len(set(args["person_ids"])) != len(args["person_ids"]):
            raise ValueError("Each person can only be selected once.")
        for person_id in args["person_ids"]:
            _find(state["people"], person_id)
            assignment = {
                "id": uuid4().hex,
                "person_id": person_id,
                "name": args["name"],
                "stars": args["stars"],
                "icon": args.get("icon"),
                "schedule": args["schedule"],
                "due_date": args["due_date"],
                "start_date": today.isoformat(),
                "active": True,
            }
            state["assignments"].append(assignment)
            if args["schedule"]["kind"] == "once":
                state["occurrences"].append(_occurrence(assignment, args["due_date"]))
        reconcile(state, today)
    elif command in ("edit_assignment", "delete_assignment"):
        assignment = _find(state["assignments"], args["id"])
        if not assignment["active"]:
            raise ValueError("This errand is no longer active.")
        if command == "delete_assignment":
            assignment["active"] = False
            for item in state["occurrences"]:
                if item["assignment_id"] == assignment["id"] and item["status"] == "open":
                    item["status"] = "cancelled"
        else:
            validate_schedule(args["schedule"], args["due_date"])
            if (assignment["schedule"]["kind"] == "once") != (args["schedule"]["kind"] == "once"):
                raise ValueError("One-off and recurring assignments cannot be converted.")
            assignment.update(
                name=args["name"],
                stars=args["stars"],
                schedule=args["schedule"],
                due_date=args["due_date"],
                start_date=today.isoformat(),
            )
            if "icon" in args:
                assignment["icon"] = args["icon"]
            for item in state["occurrences"]:
                if item["assignment_id"] == assignment["id"] and item["status"] == "open":
                    item.update(name=args["name"], stars=args["stars"])
                    if "icon" in args:
                        item["icon"] = args["icon"]
                    if args["schedule"]["kind"] == "once":
                        item["day"] = args["due_date"]
            reconcile(state, today)
    elif command in ("complete", "approve", "undo_completion"):
        _update_completion(state, command, args["id"], today, now)
    elif command == "deduct":
        _find(state["people"], args["person_id"])
        _require_negative_balance_confirmation(
            state,
            args["person_id"],
            args["stars"],
            args["confirm_negative"],
        )
        _transaction(state, args["person_id"], -args["stars"], "deduction", "", args["reason"], now)
    elif command == "undo_deduction":
        transaction = _find(state["transactions"], args["id"])
        if transaction["kind"] != "deduction" or any(
            item["kind"] == "deduction_reversal" and item["reference"] == transaction["id"]
            for item in state["transactions"]
        ):
            raise ValueError("This deduction cannot be reversed.")
        _transaction(
            state,
            transaction["person_id"],
            -transaction["amount"],
            "deduction_reversal",
            transaction["id"],
            transaction["reason"],
            now,
        )
