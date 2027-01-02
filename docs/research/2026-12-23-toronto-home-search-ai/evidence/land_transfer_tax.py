#!/usr/bin/env python3
"""Ontario and Toronto land transfer tax for the frozen buyer briefs.

Rates and first-time buyer maximums were read on 2026-12-23 from ontario.ca
("Calculating Land Transfer Tax", "Land Transfer Tax Refunds for First-Time
Homebuyers") and toronto.ca ("Municipal Land Transfer Tax"). Valid here only
for one or two single family residences priced up to CA$2 million.
"""
BANDS = [(55_000, 0.005), (250_000, 0.010), (400_000, 0.015), (2_000_000, 0.020)]


def tax(price):
    assert price <= 2_000_000
    total, low = 0.0, 0
    for high, rate in BANDS:
        total += max(0, min(price, high) - low) * rate
        low = high
    return total


for price in (650_000, 900_000):
    provincial = city = tax(price)  # same bands up to CA$2 million
    refunds = min(provincial, 4_000) + min(city, 4_475)
    print(f"price={price} ontario={provincial:.0f} toronto={city:.0f} "
          f"before_refunds={provincial + city:.0f} first_time_refunds={refunds:.0f} "
          f"net={provincial + city - refunds:.0f}")
