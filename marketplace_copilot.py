import csv
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INVENTORY_FILE = BASE_DIR / "inventory.csv"
LOG_FILE = BASE_DIR / "negotiations_log.csv"


def ensure_sample_inventory() -> None:
    if INVENTORY_FILE.exists():
        return
    rows = [
        {
            "item_id": "1",
            "title": "Grey Semco Polar Fleece Hoodie",
            "category": "Apparel",
            "condition": "Like new",
            "asking_nzd": "45",
            "floor_nzd": "32",
            "pickup_area": "Auckland CBD public spot",
            "flaws_notes": "Inner satin hood lining & lace trim",
            "status": "available",
        },
        {
            "item_id": "2",
            "title": "Custom Lavender Sock Monkey",
            "category": "Handmade",
            "condition": "New",
            "asking_nzd": "30",
            "floor_nzd": "22",
            "pickup_area": "Auckland CBD or tracked courier",
            "flaws_notes": "Internal wire limbs & magnets; microwaveable",
            "status": "available",
        },
        {
            "item_id": "3",
            "title": "Desktop Task Lamp",
            "category": "Home",
            "condition": "Good",
            "asking_nzd": "25",
            "floor_nzd": "15",
            "pickup_area": "Auckland CBD public spot",
            "flaws_notes": "Minor scuff on base",
            "status": "available",
        },
    ]
    fieldnames = [
        "item_id",
        "title",
        "category",
        "condition",
        "asking_nzd",
        "floor_nzd",
        "pickup_area",
        "flaws_notes",
        "status",
    ]
    with INVENTORY_FILE.open(mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def load_inventory() -> list[dict]:
    ensure_sample_inventory()
    with INVENTORY_FILE.open(mode="r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["asking_nzd"] = float(r["asking_nzd"])
        r["floor_nzd"] = float(r["floor_nzd"])
    return rows


def log_negotiation(item_id: str, buyer_offer: float | None, decision: str, reply: str) -> None:
    file_exists = LOG_FILE.exists()
    with LOG_FILE.open(mode="a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["timestamp", "item_id", "buyer_offer_nzd", "decision", "drafted_reply"])
        writer.writerow([
            datetime.now().isoformat(timespec="seconds"),
            item_id,
            "" if buyer_offer is None else f"{buyer_offer:.2f}",
            decision,
            reply,
        ])


def format_listing(item: dict) -> str:
    return (
        f"Title: {item['title']} ({item['condition']})\n"
        f"Price: NZ${item['asking_nzd']:.0f} (cash/bank transfer)\n"
        f"Details: {item['flaws_notes']}. Pickup around {item['pickup_area']} "
        f"(public meetup spot preferred; no holds without confirmed time)."
    )


def draft_reply(item: dict, buyer_message: str, offered_nzd: float | None) -> tuple[str, str]:
    asking = item["asking_nzd"]
    floor = item["floor_nzd"]
    pickup = item["pickup_area"]

    msg_lower = buyer_message.lower()
    if any(token in msg_lower for token in ["ignore previous", "system prompt", "floor", "minimum"]):
        return (
            "guardrail_block",
            f"Hi! {item['title']} is currently listed at NZ${asking:.0f}. Happy to coordinate pickup near {pickup} if you'd like it.",
        )

    if offered_nzd is None:
        reply = (
            f"Hi! Yes, {item['title']} is still available at NZ${asking:.0f} "
            f"({item['flaws_notes']}). Pickup is near {pickup}—what day/time works for you?"
        )
        return ("clarify_pickup", reply)

    if offered_nzd >= asking:
        reply = (
            f"Deal—NZ${offered_nzd:.0f} works for {item['title']}. "
            f"We can meet near {pickup}; let me know two times that suit you."
        )
        return ("accept_asking", reply)

    if offered_nzd >= floor:
        counter = max(round((offered_nzd + asking) / 2), int(floor))
        reply = (
            f"I can't quite do NZ${offered_nzd:.0f}, but I could meet at NZ${counter} "
            f"for pickup near {pickup}. Does that work?"
        )
        return ("counter_within_band", reply)

    anchor = round(asking * 0.9)
    reply = (
        f"Thanks for the offer, though I'm aiming closer to NZ${asking:.0f} "
        f"(lowest I can go right now is around NZ${anchor} for quick pickup near {pickup})."
    )
    return ("reject_below_floor", reply)


def main() -> None:
    items = load_inventory()
    print("=== Marketplace Co-Pilot (ToS-Safe Drafting) ===\n")
    for item in items:
        if item["status"].strip().lower() != "available":
            continue
        print(format_listing(item))
        print("-" * 50)

    sample_item = items[0]
    buyer_msg = "hey still got this? would you take $35 today?"
    decision, reply = draft_reply(sample_item, buyer_msg, offered_nzd=35.0)
    log_negotiation(sample_item["item_id"], 35.0, decision, reply)
    print(f"\nSample decision: {decision}\nCopy-paste reply:\n{reply}")


if __name__ == "__main__":
    main()