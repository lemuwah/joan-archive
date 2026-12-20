from pathlib import Path
import json
import hashlib
import re
import sys
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONTROL_DIR = ROOT / "tools" / "research_control"
if str(CONTROL_DIR) not in sys.path:
    sys.path.insert(0, str(CONTROL_DIR))

from event_spine import EVENT_FILE, record_event

TARGET_FILE = ROOT / "research_queue" / "SEARCH_TARGETS.yml"
EVENT_ID_PATTERN = re.compile(r"^EVT-[0-9a-f]{12}$")


def read_targets(target_file=None):
    """Read and validate the target registry without modifying it."""
    path = Path(target_file) if target_file else TARGET_FILE

    if not path.is_file():
        raise FileNotFoundError(f"TARGET_FILE_NOT_FOUND: {path}")

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid target registry YAML: {path}") from exc

    if not isinstance(data, dict):
        raise ValueError("Target registry must contain a YAML object.")

    targets = data.get("targets")
    if not isinstance(targets, list):
        raise ValueError("Target registry must contain a targets list.")

    seen = set()
    for index, target in enumerate(targets):
        if not isinstance(target, dict):
            raise ValueError(f"Target at index {index} must be an object.")

        target_id = target.get("target_id")
        if not isinstance(target_id, str) or not target_id.strip():
            raise ValueError(f"Target at index {index} has no valid target_id.")

        if target_id in seen:
            raise ValueError(f"Duplicate target_id in registry: {target_id}")

        seen.add(target_id)

    return targets


def _event_exists(event_file: Path, expected: dict) -> bool:
    """Find an identical target-creation event without rewriting event history."""
    if not event_file.exists():
        return False

    found = False
    with event_file.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid event JSON in {event_file} at line {line_number}; "
                    "refusing to create a target without checking event history."
                ) from exc
            if not isinstance(event, dict):
                raise ValueError(
                    f"Expected an event object in {event_file} at line "
                    f"{line_number}; refusing to create a target without "
                    "checking event history."
                )
            event_id = event.get("event_id")
            if (
                not isinstance(event_id, str)
                or not EVENT_ID_PATTERN.fullmatch(event_id)
            ):
                continue
            if all(
                field in event and event[field] == value
                for field, value in expected.items()
            ):
                found = True

    return found


def add_target(question, reason, origin_event="", target_type="DOCUMENT", person_slots=None, jurisdictions=None, record_families=None, date_range=None, name_variants=None, laws=None, disproof_record="", source_identifier="", target_file=None, event_file=None):
    payload = {
        "question": question,
        "reason": reason,
        "origin_event": origin_event,
        "target_type": target_type,
        "person_slots": person_slots or [],
        "jurisdictions": jurisdictions or [],
        "record_families": record_families or [],
        "date_range": date_range or {},
        "name_variants": name_variants or [],
        "laws": laws or [],
        "disproof_record": disproof_record,
        "source_identifier": source_identifier,
    }

    identity_payload = {
        "question": question,
        "target_type": target_type,
        "person_slots": person_slots or [],
        "jurisdictions": jurisdictions or [],
        "record_families": record_families or [],
        "date_range": date_range or {},
        "name_variants": name_variants or [],
        "source_identifier": source_identifier or "",
    }

    raw = json.dumps(
        identity_payload,
        sort_keys=True,
        ensure_ascii=False,
    )

    target = {
        "target_id": "ST-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12],
        **payload,
        "status": "READY_SHADOW",
    }

    path = Path(target_file) if target_file else TARGET_FILE

    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    else:
        data = {}

    data.setdefault("targets", [])

    existing_target = next(
        (
            item for item in data["targets"]
            if item.get("target_id") == target["target_id"]
        ),
        None,
    )

    if existing_target is None:
        data["targets"].append(target)

        target_event = {
            "agent": "SEARCH_TARGET_GENERATOR",
            "action": "NEW_SEARCH_TARGET",
            "target": target["target_id"],
            "laws": target["laws"],
            "search_scope": {
                "target_type": target["target_type"],
                "person_slots": target["person_slots"],
                "jurisdictions": target["jurisdictions"],
                "record_families": target["record_families"],
                "date_range": target["date_range"],
                "name_variants": target["name_variants"],
            },
            "source": "",
            "evidence": target["reason"],
            "result": target["question"],
            "status": target["status"],
            "contradiction": target["disproof_record"],
            "next_action": "Target is available for Stewie to select and execute under the research authority contract.",
            "parent_event": target["origin_event"],
            "event_class": "RESEARCH",
            "research_effect": "",
        }
        event_path = Path(event_file) if event_file else EVENT_FILE
        if not _event_exists(event_path, target_event):
            record_event(**target_event, event_file=event_file)
    else:
        # Reuse the canonical registry record. The candidate's origin_event
        # describes this attempted discovery, not the target's original origin.
        target = existing_target

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )

    return target

def mark_target_executed(target_id, target_file=None):
    path = Path(target_file) if target_file else TARGET_FILE

    if not path.exists():
        raise ValueError(f"TARGET_FILE_NOT_FOUND: {path}")

    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    targets = data.setdefault("targets", [])

    for target in targets:
        if target.get("target_id") != target_id:
            continue

        current_status = target.get("status")

        if current_status != "READY":
            raise ValueError(
                f"TARGET_STATUS_TRANSITION_BLOCKED: "
                f"{target_id} status={current_status}"
            )

        target["status"] = "EXECUTED"

        path.write_text(
            yaml.safe_dump(
                data,
                sort_keys=False,
                allow_unicode=True,
            ),
            encoding="utf-8",
        )

        return target

    raise ValueError(f"TARGET_NOT_FOUND: {target_id}")
