from csv import DictReader
from itertools import product
from pathlib import Path
from statistics import mean
from openpyxl import load_workbook

root = Path(__file__).resolve().parent / 'OR2_Phase3_Code'
wb = load_workbook(root / 'results/results.xlsx', data_only=True)
costs = {'base': {row[0]: row[1] for row in list(wb['جدول14'].values)[1:]}}
for name, policy, cost, *_ in list(wb['نمونه‌ها'].values)[1:]:
    costs.setdefault(name, {})[policy] = cost
wb.close()


def check(row, name):
    price, upkeep, growth, salvage, decay, rate = (float(row[k]) for k in ['P', 'M0', 'g', 'S1', 'd', 'r'])
    years = int(row['T'])
    assert years == 10 and int(row['lam']) == 1

    def total(path):
        age = int(row['a1'])
        value = 0
        for year, replace in enumerate(path):
            if replace:
                sale = salvage * (1 - decay) ** (age - 1)
                value += (price - sale) / (1 + rate) ** year
                age = 0
            value += upkeep * (1 + growth) ** age / (1 + rate) ** (year + 1)
            age += 1
        return value - salvage * (1 - decay) ** (age - 1) / (1 + rate) ** years

    best = min(total(path) for path in product([0, 1], repeat=years))
    assert abs(best - costs[name]['DP']) < 1e-9, name


with open(root / 'data/base_case.csv', encoding='utf-8-sig') as f:
    check(next(DictReader(f)), 'base')

savings = []
with open(root / 'data/synthetic_instances.csv', encoding='utf-8-sig') as f:
    for row in DictReader(f):
        name = row['Scenario_ID']
        check(row, name)
        c = costs[name]
        ref = min(c['NR'], c['FR'], c['EAC'])
        savings.append(100 * (ref - c['DP']) / ref)

assert len(savings) == 30
print('تعداد مسیرهای بررسی‌شده:', (len(savings) + 1) * 1024)
print('میانگین درصد صرفه‌جویی نسبت به بهترین مبنای هر نمونه:', round(mean(savings), 3))
print('تعداد نمونه‌های هم‌هزینه:', sum(abs(x) < 1e-9 for x in savings))
