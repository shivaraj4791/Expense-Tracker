"""Fill the database with ~6 months of demo expenses.
Run from the project root:  python -m scripts.seed_data   (add --force to append anyway)
"""
import sys
from datetime import date, timedelta

import numpy as np

from src import config, services
from src.database import init_db

TEMPLATES = {
    "Food": (["Lunch at canteen", "Swiggy order", "Groceries", "Tea and snacks"], 40, 600),
    "Transport": (["Auto fare", "Metro recharge", "Petrol", "Bus pass"], 20, 500),
    "Shopping": (["Clothes", "Amazon order", "Stationery"], 150, 3000),
    "Entertainment": (["Movie tickets", "OTT subscription", "Game top-up"], 100, 800),
    "Utilities": (["Mobile recharge", "Electricity bill", "Wi-Fi bill"], 200, 1500),
    "Health": (["Pharmacy", "Doctor consultation"], 100, 1200),
    "Education": (["Online course", "Books", "Exam fee"], 200, 2500),
    "Travel": (["Train tickets", "Weekend trip"], 300, 4000),
}


def main(months: int = 6) -> None:
    init_db()
    if not services.get_expenses_df().empty and "--force" not in sys.argv:
        print("Database already has data. Use --force to add demo data anyway.")
        return

    rng = np.random.default_rng(42)
    start = date.today() - timedelta(days=30 * months)
    names = list(TEMPLATES)
    count = 0
    for n in range(30 * months):
        d = start + timedelta(days=n)
        if d.day == 1:
            services.add_expense(d, 8000, "Rent", "Monthly rent", "Net Banking")
            count += 1
        for _ in range(int(rng.integers(0, 4))):
            cat = str(rng.choice(names))
            descs, lo, hi = TEMPLATES[cat]
            services.add_expense(
                d, round(float(rng.uniform(lo, hi)), 2), cat,
                str(rng.choice(descs)), str(rng.choice(config.PAYMENT_METHODS)),
            )
            count += 1
    print(f"Added {count} demo expenses.")


if __name__ == "__main__":
    main()