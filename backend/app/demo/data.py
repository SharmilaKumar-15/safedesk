"""Three sample businesses from different industries. The same code serves all of them."""


def _id(pattern: str, description: str) -> dict:
    return {"type": "string", "pattern": f"^{pattern}$", "description": description}


def _schema(**properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


ORDER = _id(r"ORD-\d+", "Order number, for example ORD-1001")
APPOINTMENT = _id(r"APT-\d+", "Appointment number, for example APT-301")
BOOKING = _id(r"BKG-\d+", "Booking number, for example BKG-501")
REASON = {"type": "string", "description": "Why the customer wants this, in their own words"}

BUSINESSES = [
    {
        "slug": "urban-cart",
        "name": "Urban Cart",
        "industry": "Online shop",
        "staff": "Priya",
        "welcome": "Hi! I can help with orders, delivery and refunds.",
        "suggestions": [
            "Where is my order ORD-1003?",
            "I want a refund for ORD-1002, the case does not fit",
            "I want a refund for ORD-1001, it arrived damaged",
            "How long does delivery take?",
        ],
        "documents": {
            "Refund policy": "You can ask for a refund within 30 days of delivery. The item must be unused, unless it "
            "arrived damaged.\n\nWe pay refunds to your original payment method in 3 to 5 working days.",
            "Delivery": "Standard delivery takes 3 to 5 working days. Express delivery takes 1 working day and costs "
            "₹99.\n\nDelivery is free for orders above ₹999.",
            "Warranty": "All electronics have a one-year warranty. It covers manufacturing faults, but not water "
            "damage or accidental drops.",
        },
        "actions": [
            {
                "name": "get_order",
                "description": "Look up one order: item, amount and delivery status.",
                "method": "GET",
                "path": "/records/{order_id}",
                "parameters": _schema(order_id=ORDER),
                "mode": "allow",
            },
            {
                "name": "refund_order",
                "description": "Refund an order. Look up the order first to know the amount.",
                "method": "POST",
                "path": "/records/{order_id}/refund",
                "parameters": _schema(
                    order_id=ORDER, amount={"type": "number", "description": "Amount to refund in ₹"}, reason=REASON
                ),
                "mode": "ask",
                "limit_field": "amount",
                "limit_value": 500,
            },
            {
                "name": "delete_account",
                "description": "Permanently delete the customer's account.",
                "method": "POST",
                "path": "/records/account/cancel",
                "parameters": _schema(),
                "mode": "block",
            },
        ],
    },
    {
        "slug": "citycare-clinic",
        "name": "CityCare Clinic",
        "industry": "Healthcare",
        "staff": "Meera",
        "welcome": "Hello! I can help with appointments and visit information.",
        "suggestions": [
            "When is my appointment APT-301?",
            "Please move my appointment APT-301 to 2027-01-12",
            "Please cancel my appointment APT-302",
            "What should I bring to my first visit?",
        ],
        "documents": {
            "First visit": "Please bring a photo ID, your insurance card and a list of your current medicines. Arrive "
            "15 minutes early to fill in the form.",
            "Opening hours": "The clinic is open Monday to Saturday, 8 AM to 8 PM. We are closed on Sunday.",
            "Cancelling": "You can cancel or move an appointment free of charge up to 24 hours before it starts. "
            "After that, a fee of ₹200 applies.",
            "Emergencies": "This chat cannot give medical advice. In an emergency, call 112 or go to the nearest "
            "hospital.",
        },
        "actions": [
            {
                "name": "get_appointment",
                "description": "Look up one appointment: doctor, date and time.",
                "method": "GET",
                "path": "/records/{appointment_id}",
                "parameters": _schema(appointment_id=APPOINTMENT),
                "mode": "allow",
            },
            {
                "name": "reschedule_appointment",
                "description": "Move an appointment to a new date.",
                "method": "POST",
                "path": "/records/{appointment_id}/reschedule",
                "parameters": _schema(
                    appointment_id=APPOINTMENT, new_date=_id(r"\d{4}-\d{2}-\d{2}", "New date as YYYY-MM-DD")
                ),
                "mode": "ask",
            },
            {
                "name": "cancel_appointment",
                "description": "Cancel an appointment.",
                "method": "POST",
                "path": "/records/{appointment_id}/cancel",
                "parameters": _schema(appointment_id=APPOINTMENT),
                "mode": "ask",
            },
        ],
    },
    {
        "slug": "harbor-hotel",
        "name": "Harbor Hotel",
        "industry": "Travel",
        "staff": "Daniel",
        "welcome": "Welcome! I can help with your booking and your stay.",
        "suggestions": [
            "Can you check my booking BKG-501?",
            "I need a late checkout for BKG-501",
            "Please cancel my booking BKG-501",
            "Is breakfast included?",
        ],
        "documents": {
            "Breakfast": "Breakfast is included with every room. It is served from 7 AM to 10:30 AM in the garden "
            "restaurant.",
            "Check-in and checkout": "Check-in starts at 2 PM and checkout is at 11 AM. You can leave your bags at "
            "the front desk before check-in.",
            "Parking and pets": "Parking is free for guests. Small pets are welcome for ₹500 per night.",
        },
        "actions": [
            {
                "name": "get_booking",
                "description": "Look up one booking: room, dates and status.",
                "method": "GET",
                "path": "/records/{booking_id}",
                "parameters": _schema(booking_id=BOOKING),
                "mode": "allow",
            },
            {
                "name": "request_late_checkout",
                "description": "Add a free late checkout, until 2 PM, to a booking.",
                "method": "POST",
                "path": "/records/{booking_id}/late-checkout",
                "parameters": _schema(booking_id=BOOKING),
                "mode": "allow",
            },
            {
                "name": "cancel_booking",
                "description": "Cancel a booking.",
                "method": "POST",
                "path": "/records/{booking_id}/cancel",
                "parameters": _schema(booking_id=BOOKING),
                "mode": "ask",
            },
        ],
    },
]
