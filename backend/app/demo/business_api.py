"""Pretend APIs of the three sample businesses, so the actions have something real to call.

They follow the two rules a real API should follow:
1. Check that the record belongs to the customer (X-Customer-Email).
2. Do the work once per Idempotency-Key, even when the same request arrives twice.

The data lives in memory and resets when the API restarts.
"""

from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Body, Header, HTTPException
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/demo-business", tags=["Demo business APIs"])

OWNER = "arjun@example.com"
RECORDS = {
    "ORD-1001": {"item": "Wireless headphones", "amount": 2499, "status": "delivered on 21 December"},
    "ORD-1002": {"item": "Phone case", "amount": 349, "status": "delivered on 22 December"},
    "ORD-1003": {"item": "Desk lamp", "amount": 1199, "status": "on the way, arriving tomorrow"},
    "APT-301": {"doctor": "Dr. Rao", "date": "2027-01-05", "time": "10:30", "status": "confirmed"},
    "APT-302": {"doctor": "Dr. Thomas", "date": "2027-01-08", "time": "16:00", "status": "confirmed"},
    "BKG-501": {"room": "Sea view double", "check_in": "2027-01-15", "nights": 2, "status": "confirmed"},
}
_lock = Lock()
_done: dict[str, dict] = {}  # Idempotency-Key -> the answer already given

Email = Annotated[str, Header(alias="X-Customer-Email")]
Key = Annotated[str, Header(alias="Idempotency-Key")]


def _find(record_id: str, email: str) -> dict:
    record = RECORDS.get(record_id)
    if record is None or email != OWNER:
        # The same answer for "missing" and "not yours", so nobody can guess other customers' ids.
        raise HTTPException(404, "not found")
    return record


def _once(key: str, record_id: str, email: str, new_status: str, message: str, changes: dict | None = None):
    with _lock:
        if key in _done:
            return _done[key]
        try:
            record = _find(record_id, email)
        except HTTPException:
            return JSONResponse({"message": f"I could not find {record_id} on your account."}, 404)
        if record["status"] in ("refunded", "cancelled"):
            return JSONResponse({"message": f"{record_id} was already {record['status']}."}, 409)
        record.update(changes or {}, status=new_status)
        _done[key] = {"message": message, **record}
        return _done[key]


@router.get("/records/{record_id}")
def read_record(record_id: str, email: Email):
    try:
        record = _find(record_id, email)
    except HTTPException:
        return JSONResponse({"message": f"I could not find {record_id} on your account."}, 404)
    if "item" in record:
        text = f"{record_id} ({record['item']}, ₹{record['amount']:,}) is {record['status']}."
    elif "doctor" in record:
        text = f"{record_id} with {record['doctor']} is {record['status']} for {record['date']} at {record['time']}."
    else:
        text = f"{record_id} ({record['room']}, {record['nights']} nights from {record['check_in']}) is {record['status']}."
    return {"message": text, **record}


@router.post("/records/{record_id}/refund")
def refund(record_id: str, amount: Annotated[float, Body(embed=True)], email: Email, key: Key):
    record = RECORDS.get(record_id)
    if record and email == OWNER and amount > record.get("amount", 0):
        return JSONResponse({"message": "The refund cannot be more than the order amount."}, 422)
    text = f"Your refund of ₹{amount:,.0f} for {record_id} is done. It reaches your account in 3 to 5 days."
    return _once(key, record_id, email, "refunded", text)


@router.post("/records/{record_id}/cancel")
def cancel(record_id: str, email: Email, key: Key):
    return _once(key, record_id, email, "cancelled", f"{record_id} is now cancelled.")


@router.post("/records/{record_id}/reschedule")
def reschedule(record_id: str, new_date: Annotated[str, Body(embed=True)], email: Email, key: Key):
    text = f"{record_id} is moved to {new_date}. The time stays the same."
    return _once(key, record_id, email, "confirmed", text, {"date": new_date})


@router.post("/records/{record_id}/late-checkout")
def late_checkout(record_id: str, email: Email, key: Key):
    return _once(
        key, record_id, email, "confirmed", f"Late checkout until 2 PM is added to {record_id}, free of charge."
    )
