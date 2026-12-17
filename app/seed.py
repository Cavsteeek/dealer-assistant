"""Fake inventory for learning.

Run it by hand with `python -m app.seed`, or let the app call seed_if_empty()
on startup. It only inserts when the table is empty, so restarts never duplicate rows.
"""
from app.db import get_conn

# (make, model, year, body_type, price_ngn, mileage_km, condition, color, transmission, status, days_in_stock)
CARS = [
    ("Toyota", "Camry", 2008, "sedan", 5_200_000, 142_000, "Tokunbo", "Silver", "Automatic", "available", 34),
    ("Toyota", "Camry", 2005, "sedan", 3_400_000, 198_000, "Nigerian used", "Black", "Automatic", "available", 61),
    ("Toyota", "Camry", 2012, "sedan", 8_900_000, 98_000, "Tokunbo", "White", "Automatic", "available", 12),
    ("Toyota", "Camry", 2015, "sedan", 14_500_000, 76_000, "Tokunbo", "Grey", "Automatic", "reserved", 8),
    ("Toyota", "Corolla", 2006, "sedan", 3_100_000, 210_000, "Nigerian used", "Blue", "Automatic", "available", 47),
    ("Toyota", "Corolla", 2010, "sedan", 5_800_000, 125_000, "Tokunbo", "Silver", "Automatic", "available", 22),
    ("Toyota", "Corolla", 2014, "sedan", 9_200_000, 88_000, "Tokunbo", "White", "Automatic", "available", 15),
    ("Toyota", "Corolla", 2018, "sedan", 16_500_000, 52_000, "Tokunbo", "Black", "Automatic", "sold", 5),
    ("Toyota", "RAV4", 2008, "suv", 6_800_000, 156_000, "Tokunbo", "Red", "Automatic", "available", 40),
    ("Toyota", "RAV4", 2013, "suv", 12_500_000, 91_000, "Tokunbo", "Grey", "Automatic", "available", 19),
    ("Toyota", "Highlander", 2010, "suv", 10_800_000, 134_000, "Tokunbo", "Silver", "Automatic", "available", 28),
    ("Toyota", "Highlander", 2014, "suv", 18_500_000, 82_000, "Tokunbo", "Black", "Automatic", "available", 9),
    ("Toyota", "Venza", 2011, "suv", 9_900_000, 110_000, "Tokunbo", "Brown", "Automatic", "available", 33),
    ("Toyota", "Sienna", 2009, "van", 6_500_000, 165_000, "Tokunbo", "Silver", "Automatic", "available", 52),
    ("Toyota", "Hilux", 2016, "pickup", 24_000_000, 70_000, "Tokunbo", "White", "Manual", "available", 14),
    ("Toyota", "Land Cruiser Prado", 2012, "suv", 28_000_000, 105_000, "Tokunbo", "Black", "Automatic", "reserved", 11),
    ("Toyota", "Matrix", 2008, "hatchback", 3_900_000, 148_000, "Nigerian used", "Green", "Automatic", "available", 66),
    ("Honda", "Accord", 2005, "sedan", 2_900_000, 220_000, "Nigerian used", "Silver", "Automatic", "available", 72),
    ("Honda", "Accord", 2008, "sedan", 4_600_000, 150_000, "Tokunbo", "Black", "Automatic", "available", 25),
    ("Honda", "Accord", 2013, "sedan", 9_500_000, 87_000, "Tokunbo", "Grey", "Automatic", "available", 17),
    ("Honda", "Civic", 2007, "sedan", 3_600_000, 175_000, "Nigerian used", "White", "Manual", "available", 58),
    ("Honda", "Civic", 2016, "sedan", 13_800_000, 64_000, "Tokunbo", "Red", "Automatic", "available", 7),
    ("Honda", "CR-V", 2010, "suv", 7_900_000, 128_000, "Tokunbo", "Blue", "Automatic", "available", 31),
    ("Honda", "CR-V", 2015, "suv", 15_200_000, 73_000, "Tokunbo", "White", "Automatic", "sold", 4),
    ("Honda", "Pilot", 2011, "suv", 9_400_000, 140_000, "Tokunbo", "Black", "Automatic", "available", 44),
    ("Lexus", "RX 350", 2010, "suv", 12_500_000, 118_000, "Tokunbo", "Silver", "Automatic", "available", 21),
    ("Lexus", "RX 350", 2013, "suv", 20_500_000, 79_000, "Tokunbo", "White", "Automatic", "available", 10),
    ("Lexus", "ES 350", 2009, "sedan", 7_800_000, 132_000, "Tokunbo", "Gold", "Automatic", "available", 38),
    ("Lexus", "GX 460", 2014, "suv", 31_000_000, 85_000, "Tokunbo", "Black", "Automatic", "available", 6),
    ("Mercedes-Benz", "C300", 2010, "sedan", 9_800_000, 112_000, "Tokunbo", "Black", "Automatic", "available", 27),
    ("Mercedes-Benz", "E350", 2012, "sedan", 14_200_000, 96_000, "Tokunbo", "Silver", "Automatic", "available", 18),
    ("Mercedes-Benz", "GLK 350", 2011, "suv", 11_500_000, 101_000, "Tokunbo", "White", "Automatic", "available", 36),
    ("BMW", "X5", 2011, "suv", 12_800_000, 122_000, "Tokunbo", "Grey", "Automatic", "available", 41),
    ("Ford", "Edge", 2012, "suv", 7_200_000, 115_000, "Tokunbo", "Blue", "Automatic", "available", 55),
    ("Ford", "Explorer", 2013, "suv", 10_500_000, 108_000, "Tokunbo", "Black", "Automatic", "available", 23),
    ("Hyundai", "Elantra", 2011, "sedan", 4_400_000, 135_000, "Tokunbo", "White", "Automatic", "available", 29),
    ("Hyundai", "Sonata", 2013, "sedan", 8_200_000, 92_000, "Tokunbo", "Silver", "Automatic", "available", 13),
    ("Kia", "Rio", 2012, "sedan", 4_200_000, 118_000, "Nigerian used", "Red", "Manual", "available", 49),
    ("Nissan", "Altima", 2009, "sedan", 4_800_000, 145_000, "Tokunbo", "Grey", "Automatic", "available", 37),
    ("Nissan", "Pathfinder", 2010, "suv", 8_500_000, 138_000, "Tokunbo", "Black", "Automatic", "available", 26),
    ("Peugeot", "307", 2007, "hatchback", 2_400_000, 190_000, "Nigerian used", "Blue", "Manual", "available", 80),
    ("Volkswagen", "Golf", 2010, "hatchback", 4_900_000, 123_000, "Tokunbo", "Silver", "Manual", "available", 45),
]

INSERT = """
INSERT INTO cars (make, model, year, body_type, price_ngn, mileage_km,
                  condition, color, transmission, status, date_added)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_DATE - %s)
"""


def seed_if_empty() -> int:
    """Insert the demo cars if the table has none. Returns how many were inserted."""
    with get_conn() as conn:
        existing = conn.execute("SELECT count(*) AS n FROM cars").fetchone()["n"]
        if existing:
            return 0
        # date_added = today minus days_in_stock, so "how long has it been sitting?" has real answers.
        with conn.cursor() as cur:
            cur.executemany(INSERT, CARS)
        return len(CARS)


if __name__ == "__main__":
    print(f"Seeded {seed_if_empty()} cars")
