"""Проверка самого метода: истинный эффект известен, поэтому видно, как часто анализ ошибается."""
import numpy as np
import pandas as pd

from .generate import DAYS, simulate, true_effects
from .stats import cuped, mean_test, prop_test


def conversion(df) -> "Effect":
    g = df.groupby("variant").converted.agg(["sum", "size"])
    return prop_test(*g.loc["A"], *g.loc["B"])


def revenue(df, adjust=False) -> "Effect":
    y = cuped(df.revenue, df.pre_revenue) if adjust else df.revenue.to_numpy()
    b = (df.variant == "B").to_numpy()
    return mean_test(y[~b], y[b])


def repeat(times: int, effect: bool, seed: int = 7) -> pd.DataFrame:
    """Повторяет эксперимент целиком: новые люди, новое деление, те же расчёты."""
    rng, rows = np.random.default_rng(seed), []
    metrics = {"конверсия": (conversion, "conversion"), "выручка": (revenue, "revenue"),
               "выручка + CUPED": (lambda d: revenue(d, True), "revenue")}
    for _ in range(times):
        df = simulate(rng, effect=effect)
        truth = true_effects(df)
        for name, (test, key) in metrics.items():
            e = test(df)
            rows.append((name, e.p < 0.05, e.low <= truth[key] * effect <= e.high, e.diff, truth[key] * effect))
    out = pd.DataFrame(rows, columns=["метрика", "значимо", "интервал накрыл истину", "оценка", "истина"])
    return out.groupby("метрика", sort=False).mean()


def peeking(times: int = 1000, seed: int = 7) -> tuple[float, float]:
    """A/A-тест: доля ложных побед при одном взгляде в конце и при ежедневных."""
    rng, last, ever = np.random.default_rng(seed), 0, 0
    for _ in range(times):
        df = simulate(rng, effect=False)
        t = df.pivot_table(index="day", columns="variant", values="converted", aggfunc=["sum", "size"]).cumsum()
        p = [prop_test(r["sum", "A"], r["size", "A"], r["sum", "B"], r["size", "B"]).p for _, r in t.iterrows()]
        assert len(p) == DAYS
        last += p[-1] < 0.05
        ever += min(p) < 0.05
    return last / times, ever / times
