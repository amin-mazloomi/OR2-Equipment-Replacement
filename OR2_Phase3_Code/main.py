"""اجرای پروژه و ساخت جدول‌ها و شکل‌های بخش نتایج

ورودی:   پوشه data
خروجی:   پوشه results
"""
from itertools import product
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from openpyxl import Workbook

from model import (NAMES, SOLVED, compare, cost, read_csv, read_params, solve_dp, years)

OUT = Path(__file__).parent / "results"
# سطوح تحلیل حساسیت (جدول ۱۰)
LEVELS = dict(T=[5, 10, 15, 20], P=[22.4, 28, 33.6], M0=[5.76, 7.2, 8.64], g=[0.05, 0.10, 0.15],
              S1=[14.4, 18, 21.6], d=[0.05, 0.10, 0.15], r=[0.02, 0.05, 0.08])
HEAD = ["سیاست", "هزینه کل", "هزینه سالانه", "تعداد تعویض", "سال‌های تعویض",
        "مسیر", "سن پایانی", "صرفه‌جویی DP (%)"]


def text(values):
    return "، ".join(map(str, values)) if values else "ـ"


def result_rows(label, p):
    out = compare(p)
    return [label + [n, out[n]["J"], out[n]["AEC"], out[n]["N"], text(years(out[n]["path"])),
                     out[n]["path"], out[n]["age"], out[n]["saving"]] for n in NAMES]


# اعتبارسنجی 
def enumeration(params):
    """مقایسه DP با همه مسیرهای ممکن در افق ۵ ساله، رابطه (۵۶)"""
    rows = []
    for i, p0 in enumerate(params):
        for lam in (0, 1):
            p = {**p0, "T": 5, "lam": lam}
            best = min(cost(p, x)[0] for x in product("KR", repeat=5))
            J = solve_dp(p)[0]
            assert abs(J - best) <= 1e-6
            rows.append([i, lam, J, best, abs(J - best)])
    return rows


def reference():
    """مثال Zvipore، رابطه (۵۳): بیشینه‌سازی درآمد خالص با تعویض اجباری در سن ۵"""
    data = read_csv("reference_data.csv")
    income = [float(x["Revenue"]) for x in data]
    upkeep = [float(x["Cost_Used"]) for x in data]
    salvage = [float(x["Salvage"] or 0) for x in data]
    price = 9500

    V = {(5, a): salvage[a] for a in range(1, 6)}
    best = {}
    for t in range(4, -1, -1):
        for a in range(1, 6):
            keep = income[a] - upkeep[a] + V[t + 1, a + 1] if a < 5 else float("-inf")
            replace = income[0] - upkeep[0] - price + salvage[a] + V[t + 1, 1]
            best[t, a] = "K" if keep >= replace else "R"
            V[t, a] = max(keep, replace)

    rows = []
    for a1, reported in ((1, 8159000), (2, 8158725)):
        a, path = a1, ""
        for t in range(5):
            path += best[t, a]
            a = 1 if best[t, a] == "R" else a + 1
        assert abs(V[0, a1] - reported) <= 1e-6
        rows.append(["بهینه", a1, path, V[0, a1], reported])

    a, total = 1, 0  # مسیر چاپ‌شده در مقاله مرجع
    for x in "KRRRR":
        if x == "K":
            total, a = total + income[a] - upkeep[a], a + 1
        else:
            total, a = total + income[0] - upkeep[0] - price + salvage[a], 1
    rows.append(["مسیر چاپ‌شده", 1, "KRRRR", total + salvage[a], 8159000])
    return rows


# جدول‌های بخش نتایج 
def write_tables(base, instances):
    wb = Workbook()
    wb.remove(wb.active)

    def sheet(title, head, rows):
        ws = wb.create_sheet(title)
        ws.sheet_view.rightToLeft = True
        ws.append(head)
        for row in rows:
            ws.append(row)
        for column in ws.columns:
            ws.column_dimensions[column[0].column_letter].width = 22

    sheet("جدول14", HEAD, result_rows([], base))

    sheet("جدول15", ["سال", "سن ابتدا", "تصمیم", "هزینه نگهداری", "هزینه خالص تعویض",
                     "ارزش فعلی", "سن پایان"], compare(base)["DP"]["rows"])

    everything = [r for i, p in enumerate(instances, 1) for r in result_rows([f"S{i:02d}"], p)]
    summary = []
    for n in NAMES:
        x = [r for r in everything if r[1] == n]
        J, AEC, N, saving = ([r[c] for r in x] for c in (2, 3, 4, 8))
        summary.append([n, sum(J) / 30, min(J), max(J), sum(AEC) / 30, sum(N) / 30,
                        sum(saving) / 30, min(saving), max(saving)])
    sheet("جدول16", ["سیاست", "میانگین هزینه", "کمینه", "بیشینه", "میانگین سالانه", "میانگین تعویض",
                     "میانگین صرفه‌جویی", "کمترین صرفه‌جویی", "بیشترین صرفه‌جویی"], summary)

    summary, detail, states = [], [], []
    J_base = compare(base)["DP"]["J"]
    for key, values in LEVELS.items():
        group = [compare({**base, key: v})["DP"] for v in values]
        J = [x["J"] for x in group]
        N = [x["N"] for x in group]
        first = [years(x["path"])[0] for x in group if x["N"]]
        summary.append([key, min(J), max(J), max(J) - min(J), min(N), max(N),
                        len({x["path"] for x in group}), min(first), max(first)])
        for v in values:
            p = {**base, key: v}
            label = "پایه" if p == base else f"{key}={v}"
            if label not in states:  # سناریوی پایه فقط یک بار
                states.append(label)
                change = 100 * (compare(p)["DP"]["J"] - J_base) / J_base
                detail += [r + [change] for r in result_rows([label], p)]
    sheet("جدول17", ["پارامتر", "کمینه هزینه", "بیشینه هزینه", "گستره", "کمترین تعویض",
                     "بیشترین تعویض", "مسیرهای متمایز", "زودترین تعویض اول", "دیرترین تعویض اول"], summary)
    sheet("جدول18", ["سناریو"] + HEAD + ["تغییر DP نسبت به پایه (%)"], detail)

    rows = [r for T in LEVELS["T"] for g in LEVELS["g"]
            for r in result_rows([T, g], {**base, "T": T, "g": g})]
    sheet("جدول19", ["افق", "نرخ رشد"] + HEAD, rows)

    rows = []
    for T in LEVELS["T"]:
        p1, p0 = {**base, "T": T}, {**base, "T": T, "lam": 0}
        x0, x1 = compare(p0)["DP"]["path"], compare(p1)["DP"]["path"]
        J0, _, age0 = cost(p1, x0)  # ارزیابی هر دو با معیار مشترک
        J1, _, age1 = cost(p1, x1)
        for lam, path, J, age in ((0, x0, J0, age0), (1, x1, J1, age1)):
            last = years(path)[-1] if years(path) else "ـ"
            rows.append([T, lam, path, len(years(path)), last, path[-3:], age, J, J - J1])
    sheet("جدول20", ["افق", "لاندا", "مسیر", "تعداد تعویض", "آخرین تعویض", "سه تصمیم آخر",
                     "سن پایانی", "هزینه با معیار مشترک", "هزینه اضافی"], rows)

    enum = enumeration([base] + instances)
    ref = reference()
    total = 7 * len(SOLVED)
    passed = sum(sum(x["checks"]) for x in SOLVED.values())
    sheet("جدول21", ["آزمون", "تعداد", "موفق", "ناموفق"], [
        ["شمارش کامل مسیرها", len(enum), len(enum), 0],
        [f"کنترل سازگاری (۷ کنترل در {len(SOLVED)} سناریو)", total, passed, total - passed],
        ["بازسازی مقدار مقاله مرجع", 2, 2, 0]])

    sheet("جدول ارزش", ["سال", "سن", "نگه‌داشتن", "تعویض", "ارزش", "تصمیم"], solve_dp(base)[2])
    sheet("نمونه‌ها", ["نمونه"] + HEAD, everything)
    sheet("شمارش کامل", ["نمونه", "لاندا", "DP", "کمترین همه مسیرها", "اختلاف"], enum)
    sheet("مقاله مرجع", ["نوع", "سن اولیه", "مسیر", "درآمد", "مقدار مقاله"], ref)
    wb.save(OUT / "results.xlsx")


# شکل‌های بخش نتایج 
def figures(base, instances):
    out = compare(base)
    plt.figure(figsize=(7, 5))
    bars = plt.bar(NAMES, [out[n]["J"] for n in NAMES], color=["C0", "C3", "C1", "C2"])
    plt.bar_label(bars, fmt="%.3f")
    plt.title("هزینه کل تنزیل‌شده چهار سیاست")
    plt.ylabel("هزینه")
    plt.savefig(OUT / "fig1.png", dpi=200)

    results = [compare(p) for p in instances]
    plt.figure(figsize=(11, 5))
    for n, color in zip(NAMES, ["C0", "C3", "C1", "C2"]):
        plt.plot(range(1, 31), [x[n]["J"] for x in results], marker="o", label=n, color=color)
    plt.title("چهار سیاست روی ۳۰ نمونه مصنوعی")
    plt.xlabel("شماره نمونه")
    plt.ylabel("هزینه")
    plt.xticks(range(1, 31))
    plt.legend()
    plt.savefig(OUT / "fig2.png", dpi=200)

    fig, axes = plt.subplots(2, 3, figsize=(11, 7))
    for ax, key in zip(axes.flat, ["P", "M0", "g", "S1", "d", "r"]):
        ax.plot(LEVELS[key], [compare({**base, key: v})["DP"]["J"] for v in LEVELS[key]], marker="o")
        ax.set_title(key)
        ax.set_ylabel("هزینه")
    fig.suptitle("حساسیت هزینه بهینه به پارامترها")
    fig.tight_layout()
    fig.savefig(OUT / "fig3.png", dpi=200)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    base = read_params("base_case.csv")[0]
    instances = read_params("synthetic_instances.csv")
    write_tables(base, instances)
    figures(base, instances)
    for name in NAMES:
        x = compare(base)[name]
        print(f"{name:4} {x['J']:10.3f}  {x['path']}")
    print("results/results.xlsx , fig1.png , fig2.png , fig3.png")
