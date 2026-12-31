"""منطق مسئله: خواندن داده، هزینه‌ها، برنامه‌ریزی پویا و سیاست‌های مبنا
K یعنی نگه‌داشتن و R یعنی تعویض.
"""
import csv
from pathlib import Path

DATA = Path(__file__).parent / "data"
NAMES = ["DP", "NR", "FR", "EAC"]
SOLVED = {}  # هر سناریو فقط یک بار حل می‌شود


# خواندن داده و کنترل کیفیت (بخش ۴-۷) 
def read_csv(name):
    with open(DATA / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_params(name):
    out = []
    for row in read_csv(name):
        p = {key: float(row[key]) for key in ["P", "M0", "g", "S1", "d", "r"]}
        p.update({key: int(row[key]) for key in ["T", "a1", "k", "lam"]})
        check_data(p)
        out.append(p)
    return out


def check_data(p):
    assert p["P"] > 0 and p["M0"] > 0 and p["g"] > 0 and 0 < p["d"] < 1 and p["r"] >= 0
    for a in range(1, 31):
        assert 0 < S(p, a) < p["P"]
        assert S(p, a + 1) < S(p, a) and M(p, a + 1) > M(p, a)


# توابع هزینه 
def M(p, a):  # هزینه نگهداری، رابطه (۱)
    return p["M0"] * (1 + p["g"]) ** a


def S(p, a):  # ارزش اسقاط، رابطه (۲)
    return p["S1"] * (1 - p["d"]) ** (a - 1)


def cost(p, path):
    """هزینه تنزیل‌شده یک مسیر (رابطه ۴۱)، جدول سال‌به‌سال و سن پایانی"""
    b = 1 / (1 + p["r"])
    a, total, rows = p["a1"], 0, []
    for t, x in enumerate(path, 1):
        net_buy = p["P"] - S(p, a) if x == "R" else 0
        upkeep = p["M0"] if x == "R" else M(p, a)
        value = b ** (t - 1) * net_buy + b ** t * upkeep
        next_age = 1 if x == "R" else a + 1
        rows.append([t, a, x, upkeep, net_buy, value, next_age])
        total += value
        a = next_age
    total -= p["lam"] * b ** p["T"] * S(p, a)
    return total, rows, a


# برنامه‌ریزی پویا (الگوریتم ۱) 
def solve_dp(p):
    b, T = 1 / (1 + p["r"]), p["T"]
    ages = [{p["a1"]}]  # سن‌های ممکن در هر سال
    for t in range(T):
        ages.append({a + 1 for a in ages[t]} | {1})

    V = {(T, a): -p["lam"] * S(p, a) for a in ages[T]}
    best, table = {}, []
    for t in range(T - 1, -1, -1):
        for a in sorted(ages[t]):
            keep = b * (M(p, a) + V[t + 1, a + 1])
            replace = p["P"] - S(p, a) + b * (p["M0"] + V[t + 1, 1])
            best[t, a] = "K" if keep <= replace else "R"
            V[t, a] = min(keep, replace)
            table.append([t + 1, a, keep, replace, V[t, a], best[t, a]])

    a, path = p["a1"], ""
    for t in range(T):
        path += best[t, a]
        a = 1 if best[t, a] == "R" else a + 1
    return V[0, p["a1"]], path, sorted(table)


# سیاست‌های مبنا (بخش ۵-۱۱) 
def age_rule(p, limit):  # تعویض وقتی سن به حد تعیین‌شده برسد
    a, path = p["a1"], ""
    for t in range(p["T"]):
        if a >= limit:
            path, a = path + "R", 1
        else:
            path, a = path + "K", a + 1
    return path


def economic_life(p):  # روابط (۳۶) تا (۳۹)
    b, r = 1 / (1 + p["r"]), p["r"]

    def eac(n):
        pw = p["P"] + sum(b ** (j + 1) * M(p, j) for j in range(n)) - b ** n * S(p, n)
        return pw * r / (1 - b ** n) if r > 0 else pw / n

    n_max = 30
    while min(range(1, n_max + 1), key=eac) == n_max:
        n_max += 10
    return min(range(1, n_max + 1), key=eac)


def annual(p, J):  # رابطه (۴۲)
    r, T = p["r"], p["T"]
    return J * r / (1 - (1 + r) ** -T) if r > 0 else J / T


def years(path):  # سال‌های تعویض
    return [t for t, x in enumerate(path, 1) if x == "R"]


# اجرای چهار سیاست 
def compare(p):
    key = tuple(p[x] for x in ["T", "a1", "P", "M0", "g", "S1", "d", "r", "k", "lam"])
    if key in SOLVED:
        return SOLVED[key]
    J_dp, dp_path, _ = solve_dp(p)
    paths = [dp_path, "K" * p["T"], age_rule(p, p["k"]), age_rule(p, economic_life(p))]
    out = {}
    for name, path in zip(NAMES, paths):
        J, rows, final_age = cost(p, path)
        out[name] = dict(J=J, AEC=annual(p, J), N=len(years(path)), path=path, age=final_age,
                         rows=rows, saving=100 * (J - J_dp) / J if J > 0 else None)
    out["checks"] = checks(p, J_dp, out)
    assert all(out["checks"])
    SOLVED[key] = out
    return out


def checks(p, J_dp, out):
    """هفت کنترل سازگاری بخش ۵-۱۴-۳"""
    rows = [row for n in NAMES for row in out[n]["rows"]]
    b = 1 / (1 + p["r"])
    # هر سطر: سال، سن، تصمیم، نگهداری، خرید خالص، ارزش فعلی، سن بعدی
    return [
        abs(out["DP"]["J"] - J_dp) <= 1e-6,
        all(J_dp <= out[n]["J"] + 1e-6 for n in NAMES),
        all(row[6] == row[1] + 1 for row in rows if row[2] == "K"),
        all(row[6] == 1 for row in rows if row[2] == "R"),
        out["NR"]["N"] == 0 and out["NR"]["age"] == p["a1"] + p["T"],
        all(abs(sum(r[5] for r in out[n]["rows"]) - out[n]["J"]
                - p["lam"] * b ** p["T"] * S(p, out[n]["age"])) <= 1e-6 for n in NAMES),
        all(len(out[n]["path"]) == p["T"] for n in NAMES),
    ]
