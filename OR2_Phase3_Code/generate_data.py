"""تولید ۳۰ نمونه مصنوعی (بخش ۴-۶ مقاله)"""
import csv
import numpy as np

# دامنه پارامترها (جدول ۷) به ترتیب نمونه‌برداری
RANGES = dict(P=(22.4, 33.6), M0=(5.76, 8.64), g=(0.05, 0.15),
              S1=(14.4, 21.6), d=(0.05, 0.15), r=(0.02, 0.08))
HEAD = ["Scenario_ID", "T", "a1", "P", "M0", "g", "S1", "d", "r", "k", "lam"]

rng = np.random.Generator(np.random.PCG64(42))
with open("data/synthetic_instances.csv", "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(HEAD)
    for i in range(1, 31):
        values = [format(rng.uniform(*limits), ".17g") for limits in RANGES.values()]
        writer.writerow([f"S{i:02d}", 10, 3, *values, 5, 1])
print("data/synthetic_instances.csv")
