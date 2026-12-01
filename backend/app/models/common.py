from typing import Any, Dict, List, Optional
import re
from bson import ObjectId
from pydantic import BaseModel, Field, field_validator


DAYS_OF_WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def new_id() -> str:
    return str(ObjectId())


def parse_time_to_minutes(time_str: str) -> int:
    match = TIME_RE.match(time_str.strip())
    if not match:
        raise ValueError(f"Invalid time format '{time_str}', expected HH:MM (24-hour)")
    hours = int(match.group(1))
    minutes = int(match.group(2))
    return hours * 60 + minutes


def minutes_to_time_str(minutes: int) -> str:
    h = minutes // 60
    m = minutes % 60
    return f"{h:02d}:{m:02d}"


def intervals_overlap(start1: int, end1: int, start2: int, end2: int) -> bool:
    return start1 < end2 and start2 < end1


def serialize_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if doc is None:
        return None
    out = dict(doc)
    if "_id" in out:
        out["id"] = str(out.pop("_id"))
    return out


def serialize_docs(docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [serialize_doc(d) for d in docs if d is not None]


class TimeRestriction(BaseModel):
    day: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    period_number: Optional[int] = None
    reason: Optional[str] = None

    @field_validator("day")
    @classmethod
    def validate_day(cls, v: str) -> str:
        if v not in DAYS_OF_WEEK:
            raise ValueError(f"Invalid day '{v}'. Must be one of {DAYS_OF_WEEK}")
        return v

    @field_validator("start_time", "end_time")
    @classmethod
    def validate_time(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v != "":
            parse_time_to_minutes(v)
        return v


class MessageResponse(BaseModel):
    message: str
    id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
