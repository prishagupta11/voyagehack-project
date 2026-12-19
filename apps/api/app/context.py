from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import re
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

try:
    KOLKATA_TZ: timezone | ZoneInfo = ZoneInfo("Asia/Kolkata")
except Exception:  # pragma: no cover - Windows without tzdata
    KOLKATA_TZ = timezone(timedelta(hours=5, minutes=30))

ContextSource = Literal["user", "inferred"]
BudgetLevel = Literal["budget", "mid", "premium"]
PaceLevel = Literal["relaxed", "balanced", "packed"]


class Travellers(BaseModel):
    adults: int = Field(default=1, ge=1)
    children: int = Field(default=0, ge=0)


class Budget(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    level: BudgetLevel | None = None


class TripContext(BaseModel):
    origin: str | None = None
    destination: str | None = None
    open_to_suggestions: bool = False
    start_date: date | None = None
    end_date: date | None = None
    duration_days: int | None = Field(default=None, ge=1, le=90)
    flexible_dates: bool = False
    travellers: Travellers = Field(default_factory=Travellers)
    budget: Budget = Field(default_factory=Budget)
    accommodation_pref: str | None = None
    transport_pref: str | None = None
    interests: list[str] = Field(default_factory=list)
    pace: PaceLevel | None = None
    constraints: list[str] = Field(default_factory=list)
    focus: dict[str, Any] | None = None
    last_search: dict[str, Any] | None = None
    sources: dict[str, ContextSource] = Field(default_factory=dict)
    version: int = Field(default=0, ge=0)


TRIP_CONTEXT_JSON_SCHEMA = TripContext.model_json_schema()


def kolkata_today() -> date:
    return datetime.now(KOLKATA_TZ).date()


def resolve_relative_date(value: Any, today: date | None = None) -> date | None:
    """Resolve ISO dates or relative phrases ('tomorrow', 'next weekend') in Asia/Kolkata."""
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    ref = today or kolkata_today()
    text = str(value).strip().lower()
    if text == "today":
        return ref
    if text == "tomorrow":
        return ref + timedelta(days=1)
    if text in ("this weekend", "next weekend"):
        days_to_sat = (5 - ref.weekday()) % 7
        if text == "next weekend":
            days_to_sat = days_to_sat + 7 if days_to_sat <= 1 else days_to_sat
            if days_to_sat == 0:
                days_to_sat = 7
        return ref + timedelta(days=days_to_sat)
    m = re.fullmatch(r"in\s+(\d+)\s+days?", text)
    if m:
        return ref + timedelta(days=int(m.group(1)))
    return date.fromisoformat(str(value).strip())


def merge_trip_context(
    current: TripContext,
    patch: dict[str, Any],
    source: ContextSource = "user",
    today: date | None = None,
) -> tuple[TripContext, list[dict[str, Any]]]:
    """Merge a partial patch into TripContext, validate dates, and return (updated, changes)."""
    if not patch:
        return current, []

    ref_today = today or kolkata_today()
    data = current.model_dump()
    sources: dict[str, ContextSource] = dict(current.sources)
    patch_source: ContextSource = patch.get("source") if patch.get("source") in ("user", "inferred") else source

    for key, val in patch.items():
        if key in ("version", "sources", "source"):
            continue
        if key not in TripContext.model_fields:
            raise ValueError(f"Unknown context field: {key}")
        if key in ("start_date", "end_date"):
            data[key] = resolve_relative_date(val, today=ref_today)
        elif key in ("travellers", "budget") and isinstance(val, dict):
            nested = dict(data[key])
            for nk, nv in val.items():
                if nv is not None:
                    nested[nk] = nv
            data[key] = nested
        else:
            data[key] = val
        sources[key] = patch_source

    data["sources"] = sources
    candidate = TripContext.model_validate(data)

    if "start_date" in patch and candidate.start_date is not None and candidate.start_date < ref_today:
        raise ValueError(f"start_date {candidate.start_date.isoformat()} cannot be in the past")
    if candidate.start_date is not None and candidate.end_date is not None:
        if candidate.end_date < candidate.start_date:
            raise ValueError(
                f"end_date {candidate.end_date.isoformat()} cannot be before start_date {candidate.start_date.isoformat()}"
            )

    old_dump = current.model_dump(mode="json")
    new_dump = candidate.model_dump(mode="json")
    changes: list[dict[str, Any]] = []
    for key in TripContext.model_fields:
        if key in ("version", "sources"):
            continue
        if old_dump.get(key) != new_dump.get(key) or current.sources.get(key) != sources.get(key):
            changes.append({"field": key, "old": old_dump.get(key), "new": new_dump.get(key)})

    if changes:
        candidate = candidate.model_copy(update={"version": current.version + 1})
    return candidate, changes


def compute_missing_required(ctx: TripContext) -> list[str]:
    """Return required slots that are still missing from TripContext."""
    missing: list[str] = []
    if not ctx.origin:
        missing.append("origin")
    if not ctx.destination and not ctx.open_to_suggestions:
        missing.append("destination (or open to suggestions)")
    if ctx.start_date is None and ctx.duration_days is None:
        missing.append("start date or duration")
    if "travellers" not in ctx.sources and ctx.travellers.adults == 1 and ctx.travellers.children == 0:
        missing.append("travellers")
    if ctx.budget.amount is None and ctx.budget.level is None:
        missing.append("budget")
    return missing


def derive_trip_title(ctx: TripContext, fallback: str = "New trip") -> str:
    """Derive a clean trip title from origin and destination without an LLM call."""
    origin = (ctx.origin or "").strip()
    dest = (ctx.destination or "").strip()
    if origin and dest:
        return f"{origin} to {dest} Trip"
    if dest:
        return f"{dest} Trip"
    if origin:
        return f"Trip from {origin}"
    return fallback
