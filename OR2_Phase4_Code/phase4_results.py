from pathlib import Path
from statistics import mean, median, stdev

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'results'
PARAMS = {'T': 'طول افق', 'P': 'قیمت خرید', 'M0': 'نگهداری تجهیز نو', 'g': 'رشد هزینه نگهداری',
          'S1': 'ارزش اسقاط یک‌ساله', 'd': 'افت ارزش اسقاط', 'r': 'نرخ تنزیل'}
POLICIES = ['NR', 'FR', 'EAC']


def sheet(wb, name, header, rows):
    ws = wb.create_sheet(name)
    ws.sheet_view.rightToLeft = True
    ws.freeze_panes = 'A2'
    ws.append(header)
    for row in rows:
        ws.append(row)
    ws.row_dimensions[1].height = 36
    for col in ws.columns:
        top = col[0]
        ws.column_dimensions[top.column_letter].width = max(17, len(top.value) + 2)
        top.fill = PatternFill('solid', fgColor='D9E2F3')
        for cell in col:
            cell.font = Font(name='B Nazanin' if cell.row == 1 else 'Times New Roman',
                             size=10, bold=cell.row == 1)
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            if isinstance(cell.value, float):
                cell.number_format = '0.000'


def sensitivity(base, rows):
    table, bars = [], []
    for rank, (key, low, high, span, *_) in enumerate(sorted(rows, key=lambda x: -x[3]), 1):
        left = 100 * (low - base) / base
        right = 100 * (high - base) / base
        width = 100 * span / base
        table.append([rank, key, low, high, span, width, -left, right])
        bars.append([key, left, right, width])
    return table, bars


def savings(rows):
    cost = {(sid, policy): value for sid, policy, value, *_ in rows}
    samples = sorted({r[0] for r in rows})
    table, detail, quartiles = [], [], []
    for policy in POLICIES:
        gaps, rates = [], []
        for sid in samples:
            ref, dp = cost[sid, policy], cost[sid, 'DP']
            gap = ref - dp
            rate = 100 * gap / ref
            gaps.append(gap)
            rates.append(rate)
            detail.append([sid, policy, ref, dp, gap, rate])
        better = sum(g > 1e-9 for g in gaps)
        ties = sum(abs(g) <= 1e-9 for g in gaps)
        table.append([policy, better, ties, len(gaps) - better - ties, mean(rates), median(rates),
                      stdev(rates), min(rates), max(rates), mean(gaps)])
        q1, q3 = np.percentile(rates, [25, 75])
        quartiles.append([policy, q1, q3, mean(gaps), sum(gaps)])
    return table, detail, quartiles


def boundary(rows):
    paths = {(r[0], r[1]): r for r in rows}
    table, timeline = [], []
    for t in sorted({r[0] for r in rows}):
        # هزینه هر دو مسیر با احتساب ارزش فروش پایانی محاسبه شده است.
        a, b = paths[t, 0], paths[t, 1]
        table.append([t, a[8], b[7], 100 * a[8] / b[7], a[4], b[4]])
        for r in (a, b):
            years = '، '.join(str(i) for i, action in enumerate(r[2], 1) if action == 'R')
            timeline.append([t, r[1], years or 'ـ', r[8], 100 * r[8] / b[7]])
    return table, timeline


def save(name):
    plt.tight_layout()
    plt.savefig(OUT / name, dpi=240)
    plt.close()


def figures(bars, horizons, growth, costs, counts, detail, timeline):
    plt.rcParams.update({'font.family': ['B Nazanin', 'Times New Roman', 'DejaVu Sans'],
                         'font.size': 10, 'axes.unicode_minus': False})
    fig, ax = plt.subplots(figsize=(6.3, 3.8))
    keys, low, high, _ = zip(*bars)
    y = range(len(keys))
    ax.barh(y, low, height=.55, color='C0', label='کاهش هزینه')
    ax.barh(y, high, height=.55, color='C1', label='افزایش هزینه')
    ax.axvline(0, color='black', lw=.7)
    for i in y:
        ax.text(low[i] - 2, i, f'{abs(low[i]):.1f}', ha='right', va='center')
        ax.text(high[i] + 2, i, f'{high[i]:.1f}', va='center')
    ax.set_yticks(y, [PARAMS[k] for k in keys])
    ax.invert_yaxis()
    ax.set_xlim(min(low) - 18, max(high) + 18)
    ax.set_xlabel('تغییر هزینه بهینه نسبت به پایه، درصد')
    ax.set_title('حساسیت یک‌عاملی هزینه بهینه')
    ax.legend(loc='lower right')
    save('fig4_sensitivity.png')

    fig, ax = plt.subplots(figsize=(6.3, 3.8))
    image = ax.imshow(costs, cmap='Blues', aspect='auto', vmin=0)
    for i, j in np.ndindex(np.shape(costs)):
        value = costs[i][j]
        color = 'white' if image.norm(value) > .59 else 'black'
        ax.text(j, i, f'{value:.3f}\n{counts[i][j]} تعویض', ha='center', va='center', color=color)
    ax.set_xticks(range(len(growth)), [f'{100*g:g}' for g in growth])
    ax.set_yticks(range(len(horizons)), horizons)
    ax.set_xlabel('نرخ رشد سالانه هزینه نگهداری، درصد')
    ax.set_ylabel('افق برنامه‌ریزی، سال')
    ax.set_title('هزینه بهینه و تعداد تعویض‌ها')
    save('fig5_heatmap.png')

    fig, axes = plt.subplots(1, 2, figsize=(6.3, 3.25), sharey=True)
    rng = np.random.default_rng(42)
    for ax, col, title in zip(axes, [5, 4], ['صرفه‌جویی نسبی، درصد', 'صرفه‌جویی مطلق، واحد پولی']):
        for i, (key, color) in enumerate(zip(POLICIES, ['C3', 'C1', 'C2'])):
            x = [r[col] for r in detail if r[1] == key]
            ax.boxplot(x, positions=[i], widths=.5, orientation='horizontal', showfliers=False,
                       patch_artist=True, boxprops=dict(facecolor=color, alpha=.23),
                       medianprops=dict(color='black'))
            ax.scatter(x, i + rng.uniform(-.16, .16, len(x)), color=color, s=10, edgecolor='white', lw=.25)
            ax.scatter(mean(x), i, marker='D', color='white', edgecolor='black', s=18, zorder=4)
        ax.set_yticks(range(3), ['عدم تعویض', 'دوره ثابت', 'عمر اقتصادی'])
        ax.set_xlabel(title)
    fig.suptitle('صرفه‌جویی برنامه بهینه در ۳۰ نمونه مصنوعی')
    save('fig6_savings.png')

    fig, ax = plt.subplots(figsize=(6.3, 3.8))
    labels = []
    for i, (t, lam, years, *_) in enumerate(timeline):
        labels.append(f'{t} سال، ' + ('با ارزش پایانی' if lam else 'بدون ارزش پایانی'))
        ax.hlines(i, 1, t, color='0.8', lw=1)
        if years == 'ـ':
            ax.text(3, i, 'بدون تعویض', ha='center', va='center', backgroundcolor='white')
        else:
            for year in years.split('، '):
                ax.plot(int(year), i, 'o' if lam else 's', color='C0' if lam else 'C1')
    ax.set_yticks(range(len(labels)), labels)
    ax.set_ylim(len(labels) - .5, -.5)
    ax.set_xticks(range(1, max(horizons) + 1))
    ax.set_xlabel('سال تعویض')
    ax.set_title('زمان‌بندی تعویض با لحاظ و حذف ارزش پایانی')
    save('fig7_boundary_timeline.png')


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    source = load_workbook(ROOT.parent / 'OR2_Phase3_Code/results/results.xlsx', data_only=True)

    def rows(name):
        return list(source[name].values)[1:]

    base = next(r[1] for r in rows('جدول14') if r[0] == 'DP')
    t22, bars = sensitivity(base, rows('جدول17'))
    t23, detail, quartiles = savings(rows('نمونه‌ها'))
    t24, timeline = boundary(rows('جدول20'))
    dp = {(r[0], r[1]): r for r in rows('جدول19') if r[2] == 'DP'}
    source.close()
    horizons = sorted({t for t, g in dp})
    growth = sorted({g for t, g in dp})
    costs = [[dp[t, g][3] for g in growth] for t in horizons]
    counts = [[dp[t, g][5] for g in growth] for t in horizons]
    assert len(detail) == 90 and len(dp) == 12 and len(timeline) == 8
    assert all(r[3] == 0 for r in t23)

    wb = Workbook()
    wb.remove(wb.active)
    sheet(wb, 'جدول22', ['رتبه', 'پارامتر', 'کمینه J', 'بیشینه J', 'گستره J', 'گستره نسبی (% از J پایه)',
                         'کاهش هزینه نسبت به پایه (%)', 'افزایش هزینه نسبت به پایه (%)'], t22)
    sheet(wb, 'جدول23', ['سیاست مبنا', 'بهتر', 'هم‌هزینه', 'بدتر', 'میانگین صرفه‌جویی (%)', 'میانه (%)',
                         'انحراف معیار نمونه (%)', 'کمینه (%)', 'بیشینه (%)', 'میانگین صرفه‌جویی مطلق (واحد پولی)'], t23)
    sheet(wb, 'جدول24', ['افق T', 'هزینه اضافی ناشی از λ=0 (واحد پولی)', 'هزینه بهینه λ=1 (J*)',
                         'نسبت هزینه اضافی به J* (%)', 'آخرین تعویض λ=0', 'آخرین تعویض λ=1'], t24)
    sheet(wb, 'داده شکل4', ['پارامتر', 'کمینه انحراف (%)', 'بیشینه انحراف (%)', 'گستره نسبی (%)'], bars)
    header = ['افق T'] + [f'g={g:.2f}' for g in growth]
    sheet(wb, 'داده شکل5', header, [[t] + r for t, r in zip(horizons, costs)])
    sheet(wb, 'تعداد تعویض شکل5', header, [[t] + r for t, r in zip(horizons, counts)])
    sheet(wb, 'داده شکل7', ['افق T', 'شرط مرزی', 'سال‌های تعویض', 'هزینه اضافی (واحد پولی)',
                            'نسبت هزینه اضافی (%)'], timeline)
    sheet(wb, 'داده شکل6', ['نمونه', 'سیاست مبنا', 'هزینه مبنا', 'هزینه DP', 'صرفه‌جویی مطلق (واحد پولی)',
                            'صرفه‌جویی نسبی (%)'], detail)
    sheet(wb, 'آمار تکمیلی شکل6', ['سیاست مبنا', 'چارک اول (%)', 'چارک سوم (%)', 'میانگین صرفه‌جویی مطلق (واحد پولی)',
                                   'مجموع صرفه‌جویی مطلق (واحد پولی)'], quartiles)
    wb.save(OUT / 'phase4_results.xlsx')
    figures(bars, horizons, growth, costs, counts, detail, timeline)
