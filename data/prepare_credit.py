"""Extract the four model fields from the public OpenIntro loans_full_schema CSV."""
import csv
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import sys


def extract(source, destination):
    digest = sha256(source.read_bytes()).hexdigest()
    if digest != "9c8d2c6476f718c7493b26af7acc51379d2ab0e5ba2e12f5316b74488194bcd6":
        raise ValueError("Unexpected upstream CSV fingerprint.")
    with source.open(newline="", encoding="utf8") as src, destination.open("w", newline="", encoding="utf8") as dst:
        out = csv.writer(dst, lineterminator="\n")
        out.writerow(["state", "grade", "principal_usd", "coupon_bp"])
        for row in csv.DictReader(src):
            rate = Decimal(row["interest_rate"]) * 100
            if rate != int(rate):
                raise ValueError("Coupon has sub-basis-point precision.")
            out.writerow([row["state"], row["grade"], int(row["loan_amount"]), int(rate)])


if __name__ == "__main__":
    extract(Path(sys.argv[1]), Path(__file__).with_name("credit.csv"))
