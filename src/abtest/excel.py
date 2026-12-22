"""reports/ab_report.xlsx: тот же расчёт конверсии живыми формулами Excel.

    python -m abtest.excel
"""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from .load import ROOT, connect

HEAD, INPUT = PatternFill("solid", fgColor="E8EEF7"), PatternFill("solid", fgColor="FFF4CC")


def rows(ws, data):
    for row in data:
        ws.append(row)
    ws.column_dimensions["A"].width = 44
    for col in "BCDEFG":
        ws.column_dimensions[col].width = 18


def build(df):
    wb = Workbook()
    ws, seg, size, data = wb.active, wb.create_sheet("Платформы"), wb.create_sheet("Размер выборки"), wb.create_sheet("Люди")
    ws.title = "Итог"
    last = len(df) + 1
    col = {name: f"Люди!${c}$2:${c}${last}" for name, c in zip(df.columns, "ABCDEFGH")}
    count = lambda v, *more: f'COUNTIFS({col["variant"]},"{v}"' + "".join(f",{col[c]},{x}" for c, x in more) + ")"

    rows(ws, [
        ["A/B-тест оформления заказа (данные сгенерированы)"],
        ["", "A: три шага", "B: одна страница"],
        ["Людей", "=" + count("A"), "=" + count("B")],
        ["Купили", "=" + count("A", ("converted", 1)), "=" + count("B", ("converted", 1))],
        ["Конверсия", "=B4/B3", "=C4/C3"],
        ["Выручка на человека, тенге"] + [f'=AVERAGEIFS({col["revenue"]},{col["variant"]},"{v}")' for v in "AB"],
        ["Отменили первый заказ, доля покупателей"] + [f'={count(v, ("first_cancelled", 1))}/{c}4' for v, c in zip("AB", "BC")],
        [],
        ["Проверка деления 50 на 50 (SRM), p-value", "=CHIDIST((B3-C3)^2/(B3+C3),1)"],
        ["Разница конверсии", "=C5-B5"],
        ["Общая доля", "=(B4+C4)/(B3+C3)"],
        ["z", "=B10/SQRT(B11*(1-B11)*(1/B3+1/C3))"],
        ["p-value", "=2*(1-NORMSDIST(ABS(B12)))"],
        ["Стандартная ошибка разницы", "=SQRT(B5*(1-B5)/B3+C5*(1-C5)/C3)"],
        ["95 % интервал: от", "=B10-NORMSINV(0.975)*B14"],
        ["95 % интервал: до", "=B10+NORMSINV(0.975)*B14"],
    ])
    rows(seg, [["Платформа", "Людей A", "Людей B", "Конверсия A", "Конверсия B", "Разница"]] + [
        [p] + ["=" + count(v, ("platform", f"$A{i}")) for v in "AB"]
        + [f'={count(v, ("platform", f"$A{i}"), ("converted", 1))}/{c}{i}' for v, c in zip("AB", "BC")] + [f"=E{i}-D{i}"]
        for i, p in enumerate(sorted(df.platform.unique()), 2)])
    rows(size, [
        ["Калькулятор: меняй жёлтые ячейки"], ["Текущая конверсия", 0.40], ["Минимальный интересный эффект", 0.02],
        ["Уровень значимости", 0.05], ["Мощность", 0.80],
        ["Людей в каждой группе", "=ROUNDUP((NORMSINV(1-B4/2)+NORMSINV(B5))^2*(B2*(1-B2)+(B2+B3)*(1-B2-B3))/B3^2,0)"],
    ])
    rows(data, [list(df.columns), *df.itertuples(index=False, name=None)])
    data.freeze_panes, data.auto_filter.ref = "A2", f"A1:H{last}"

    for cell in [ws["A1"], size["A1"], size["A6"], size["B6"], *ws[2], *seg[1], *data[1]]:
        cell.font = Font(bold=True)
    for cell in [*ws[2], *seg[1], *data[1]]:
        cell.fill = HEAD
    for r in range(2, 6):
        size[f"B{r}"].fill = INPUT
    percent = ["B5", "C5", "B7", "C7", "B10", "B11", "B14", "B15", "B16"]
    for cell in [ws[c] for c in percent] + [c for r in seg.iter_rows(min_row=2, min_col=4) for c in r] + [size[f"B{r}"] for r in range(2, 6)]:
        cell.number_format = "0.00%"
    for c in ("B9", "B12", "B13"):
        ws[c].number_format = "0.0000"
    ws["B6"].number_format = ws["C6"].number_format = "#,##0"
    return wb


if __name__ == "__main__":
    df = connect().table("user_metrics").df()
    df["day"] = df.day.dt.date
    build(df).save(ROOT / "reports" / "ab_report.xlsx")
    print("reports/ab_report.xlsx")
