"""Create a real business and its first staff key.

python -m app.add_business my-shop "My Shop" "Online shop" "Asha"
"""

import secrets
import sys

from app.db import SessionLocal
from app.models import Business, Staff
from app.security import hash_key


def main() -> None:
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    slug, name, industry, staff_name = sys.argv[1:]
    key = f"sd_{secrets.token_urlsafe(32)}"
    with SessionLocal() as db:
        business = Business(slug=slug, name=name, industry=industry, welcome=f"Hi! How can {name} help you today?")
        db.add(business)
        db.flush()
        db.add(Staff(business_id=business.id, name=staff_name, key_hash=hash_key(key)))
        db.commit()
    print(f"Staff key for {staff_name} (shown only once): {key}")


if __name__ == "__main__":
    main()
