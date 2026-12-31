import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import Depends, Header, HTTPException

IST = timezone(timedelta(hours=5, minutes=30))


def _supabase_url() -> str:
    return os.getenv("SUPABASE_URL", "").strip().rstrip("/")


def _service_key() -> str:
    return os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()


def get_owner_email() -> str:
    return os.getenv("OWNER_EMAIL", "").strip().lower()


def _service_headers(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    key = _service_key()
    if not _supabase_url() or not key:
        raise HTTPException(
            status_code=500,
            detail="Server missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY",
        )
    headers = {
        "apikey": key,
        "Content-Type": "application/json",
    }
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    if extra:
        headers.update(extra)
    return headers


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _format_ist_date_time(iso_str: str) -> Tuple[str, str]:
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(IST)
        return dt.strftime("%d %b %Y"), dt.strftime("%I:%M %p")
    except Exception:
        now = datetime.now(IST)
        return now.strftime("%d %b %Y"), now.strftime("%I:%M %p")


async def verify_supabase_token(token: str) -> Dict[str, Any]:
    """Verify the user's Supabase JWT directly with Supabase Auth."""
    if not token:
        raise HTTPException(status_code=401, detail="Login required")

    key = _service_key()
    url_base = _supabase_url()
    if not url_base or not key:
        raise HTTPException(
            status_code=500,
            detail="Server missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY",
        )

    url = f"{url_base}/auth/v1/user"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {token}",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url, headers=headers)

    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid or expired login token")

    data = resp.json()
    email = (data.get("email") or "").strip().lower()
    email_verified = bool(data.get("email_confirmed_at"))
    owner_email = get_owner_email()
    return {
        "id": data["id"],
        "email": email,
        "user_metadata": data.get("user_metadata") or {},
        "is_owner": bool(owner_email and email == owner_email and email_verified),
    }


async def ensure_profile(user: Dict[str, Any]) -> Dict[str, Any]:
    """Make sure the user has a profile row and update last_active_at."""
    uid = user["id"]
    now_iso = _utc_now_iso()
    base = f"{_supabase_url()}/rest/v1/profiles"

    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            base,
            headers=_service_headers(),
            params={"id": f"eq.{uid}", "select": "*"},
        )
        rows = r.json() if r.status_code == 200 else []

        if rows:
            profile = rows[0]
            await client.patch(
                base,
                headers=_service_headers(),
                params={"id": f"eq.{uid}"},
                json={"last_active_at": now_iso},
            )
            profile["last_active_at"] = now_iso
            return profile

        meta = user.get("user_metadata") or {}
        prefill_name = (meta.get("full_name") or meta.get("name") or "").strip()
        new_row = {
            "id": uid,
            "email": user["email"],
            "full_name": prefill_name,
            "business_name": "",
            "onboarding_complete": False,
            "last_active_at": now_iso,
        }
        ins = await client.post(
            base,
            headers=_service_headers({"Prefer": "return=representation"}),
            json=new_row,
        )
        if ins.status_code in (200, 201) and ins.json():
            return ins.json()[0]
        return new_row


async def update_user_profile(
    user_id: str, full_name: str, business_name: str
) -> Dict[str, Any]:
    base = f"{_supabase_url()}/rest/v1/profiles"
    payload = {
        "full_name": full_name.strip(),
        "business_name": business_name.strip(),
        "onboarding_complete": True,
        "last_active_at": _utc_now_iso(),
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.patch(
            base,
            headers=_service_headers({"Prefer": "return=representation"}),
            params={"id": f"eq.{user_id}"},
            json=payload,
        )
    if resp.status_code not in (200, 201) or not resp.json():
        raise HTTPException(status_code=500, detail="Could not save profile")
    return resp.json()[0]


async def get_current_user(
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Authorization Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    user = await verify_supabase_token(token)
    profile = await ensure_profile(user)
    user["profile"] = profile
    return user


async def require_owner(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if not user.get("is_owner"):
        raise HTTPException(status_code=403, detail="Forbidden: Owner access only")
    return user


async def get_settings() -> Dict[str, Any]:
    base = f"{_supabase_url()}/rest/v1/settings"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            base,
            headers=_service_headers(),
            params={"id": "eq.1", "select": "*"},
        )
    if resp.status_code == 200 and resp.json():
        row = resp.json()[0]
        return {
            "cost_per_minute": float(row.get("cost_per_minute", 1.6)),
            "value_per_lead": float(row.get("value_per_lead", 500.0)),
            "updated_at": row.get("updated_at"),
        }
    return {"cost_per_minute": 1.6, "value_per_lead": 500.0, "updated_at": None}


async def update_settings(cost_per_minute: float, value_per_lead: float) -> Dict[str, Any]:
    if cost_per_minute < 0 or value_per_lead < 0:
        raise HTTPException(status_code=400, detail="Rates cannot be negative")

    base = f"{_supabase_url()}/rest/v1/settings"
    payload = {
        "id": 1,
        "cost_per_minute": round(float(cost_per_minute), 2),
        "value_per_lead": round(float(value_per_lead), 2),
        "updated_at": _utc_now_iso(),
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            base,
            headers=_service_headers({"Prefer": "resolution=merge-duplicates,return=representation"}),
            params={"on_conflict": "id"},
            json=payload,
        )
    if resp.status_code not in (200, 201):
        raise HTTPException(status_code=500, detail="Failed to update settings")
    row = resp.json()[0]
    return {
        "cost_per_minute": float(row["cost_per_minute"]),
        "value_per_lead": float(row["value_per_lead"]),
        "updated_at": row.get("updated_at"),
    }


async def save_supabase_call(
    user_id: str,
    session_id: str,
    started_at_iso: str,
    ended_at_iso: str,
    duration_seconds: int,
    transcript: List[Dict[str, str]],
    is_lead: bool,
    ended_reason: str,
    summary: Dict[str, Any],
) -> Dict[str, Any]:
    """Backend-only write of a completed call (no audio stored)."""
    base = f"{_supabase_url()}/rest/v1/calls"
    payload = {
        "user_id": user_id,
        "session_id": session_id,
        "started_at": started_at_iso,
        "ended_at": ended_at_iso,
        "duration_seconds": max(0, int(duration_seconds)),
        "transcript": transcript,
        "is_lead": bool(is_lead),
        "ended_reason": ended_reason,
        "summary": summary,
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            base,
            headers=_service_headers({"Prefer": "return=representation"}),
            json=payload,
        )
        await client.patch(
            f"{_supabase_url()}/rest/v1/profiles",
            headers=_service_headers(),
            params={"id": f"eq.{user_id}"},
            json={"last_active_at": ended_at_iso},
        )
    if resp.status_code not in (200, 201) or not resp.json():
        raise RuntimeError(f"Supabase call save failed ({resp.status_code}): {resp.text}")

    row = resp.json()[0]
    call_date, call_time = _format_ist_date_time(row["started_at"])
    return {
        "id": row["id"],
        "call_date": call_date,
        "call_time": call_time,
    }


def _format_call_row(row: Dict[str, Any], call_number: int) -> Dict[str, Any]:
    summary = row.get("summary") or {}
    secs = max(0, int(row.get("duration_seconds") or 0))
    call_date, call_time = _format_ist_date_time(row.get("started_at") or "")
    return {
        "id": row["id"],
        "call_number": call_number,
        "session_id": row.get("session_id", ""),
        "started_at": row.get("started_at"),
        "ended_at": row.get("ended_at"),
        "call_date": call_date,
        "call_time": call_time,
        "duration_seconds": secs,
        "duration": f"{secs // 60:02d}:{secs % 60:02d}",
        "transcript": row.get("transcript") or [],
        "is_lead": bool(row.get("is_lead", False)),
        "ended_reason": row.get("ended_reason", "completed"),
        "name": summary.get("name", ""),
        "phone": summary.get("phone", ""),
        "email": summary.get("email", ""),
        "about": summary.get("about", ""),
        "conclusion": summary.get("conclusion", ""),
        "priority": summary.get("priority", "Normal"),
        "intent": summary.get("intent", "General"),
        "language": summary.get("language", ""),
        "tags": summary.get("tags") or [],
    }


async def get_user_dashboard_data(target_user_id: str, read_only: bool = False) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        prof_resp = await client.get(
            f"{_supabase_url()}/rest/v1/profiles",
            headers=_service_headers(),
            params={"id": f"eq.{target_user_id}", "select": "*"},
        )
        prof_rows = prof_resp.json() if prof_resp.status_code == 200 else []
        if not prof_rows:
            raise HTTPException(status_code=404, detail="User not found")
        profile = prof_rows[0]

        calls_resp = await client.get(
            f"{_supabase_url()}/rest/v1/calls",
            headers=_service_headers(),
            params={
                "user_id": f"eq.{target_user_id}",
                "select": "*",
                "order": "started_at.desc",
            },
        )
        raw_calls = calls_resp.json() if calls_resp.status_code == 200 else []

    settings = await get_settings()
    total_calls = len(raw_calls)
    formatted_calls = [
        _format_call_row(row, total_calls - idx) for idx, row in enumerate(raw_calls)
    ]

    total_seconds = sum(c["duration_seconds"] for c in formatted_calls)
    total_minutes = round(total_seconds / 60.0, 2)
    leads = sum(1 for c in formatted_calls if c["is_lead"])
    cost_per_min = settings["cost_per_minute"]
    value_per_lead = settings["value_per_lead"]

    roi = {
        "total_calls": total_calls,
        "total_seconds": total_seconds,
        "total_minutes": total_minutes,
        "leads": leads,
        "cost_per_minute": cost_per_min,
        "value_per_lead": value_per_lead,
        "cost_of_calls": round(total_minutes * cost_per_min, 2),
        "estimated_revenue": round(leads * value_per_lead, 2),
    }

    return {
        "profile": profile,
        "calls": formatted_calls,
        "roi": roi,
        "settings": settings,
        "read_only": read_only,
    }


async def list_all_viewers(search: str = "") -> List[Dict[str, Any]]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        prof_resp = await client.get(
            f"{_supabase_url()}/rest/v1/profiles",
            headers=_service_headers(),
            params={"select": "*", "order": "created_at.desc"},
        )
        profiles = prof_resp.json() if prof_resp.status_code == 200 else []

        calls_resp = await client.get(
            f"{_supabase_url()}/rest/v1/calls",
            headers=_service_headers(),
            params={"select": "user_id,duration_seconds,is_lead"},
        )
        calls = calls_resp.json() if calls_resp.status_code == 200 else []

    stats: Dict[str, Dict[str, Any]] = {}
    for c in calls:
        uid = c.get("user_id")
        if not uid:
            continue
        bucket = stats.setdefault(uid, {"total_calls": 0, "total_seconds": 0, "leads": 0})
        bucket["total_calls"] += 1
        bucket["total_seconds"] += int(c.get("duration_seconds") or 0)
        if c.get("is_lead"):
            bucket["leads"] += 1

    q = search.strip().lower()
    result = []
    for p in profiles:
        if q:
            haystack = " ".join([
                str(p.get("full_name") or ""),
                str(p.get("email") or ""),
                str(p.get("business_name") or ""),
            ]).lower()
            if q not in haystack:
                continue
        s = stats.get(p["id"], {"total_calls": 0, "total_seconds": 0, "leads": 0})
        result.append({
            "id": p["id"],
            "full_name": p.get("full_name", ""),
            "email": p.get("email", ""),
            "business_name": p.get("business_name", ""),
            "created_at": p.get("created_at"),
            "last_active_at": p.get("last_active_at"),
            "total_calls": s["total_calls"],
            "total_minutes": round(s["total_seconds"] / 60.0, 2),
            "leads": s["leads"],
        })
    return result