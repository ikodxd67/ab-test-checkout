"""Статистика A/B-теста. Формулы написаны явно, tests/test_stats.py сверяет их со scipy."""
from math import ceil, sqrt
from typing import NamedTuple

import numpy as np
from scipy import stats

Z95 = stats.norm.ppf(0.975)


class Effect(NamedTuple):
    a: float
    b: float
    diff: float
    low: float      # границы 95 % доверительного интервала разницы
    high: float
    p: float


def sample_size(base: float, mde: float, alpha: float = 0.05, power: float = 0.80) -> int:
    """Сколько людей нужно в каждой группе, чтобы заметить рост доли с base на mde."""
    z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    new = base + mde
    return ceil(z**2 * (base * (1 - base) + new * (1 - new)) / mde**2)


def srm(n_a: int, n_b: int) -> float:
    """p-value того, что деление 50 на 50 случайно дало такие размеры."""
    return stats.chisquare([n_a, n_b]).pvalue


def prop_test(x_a: int, n_a: int, x_b: int, n_b: int) -> Effect:
    """Две доли: z-тест с общей долей для p-value, интервал — без объединения."""
    a, b, pooled = x_a / n_a, x_b / n_b, (x_a + x_b) / (n_a + n_b)
    z = (b - a) / sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    se = sqrt(a * (1 - a) / n_a + b * (1 - b) / n_b)
    return Effect(a, b, b - a, b - a - Z95 * se, b - a + Z95 * se, 2 * stats.norm.sf(abs(z)))


def mean_test(a, b) -> Effect:
    """Два средних: t-тест Уэлча, разброс групп может отличаться."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se, diff = sqrt(va + vb), b.mean() - a.mean()
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    t = stats.t.ppf(0.975, df)
    return Effect(a.mean(), b.mean(), diff, diff - t * se, diff + t * se, 2 * stats.t.sf(abs(diff / se), df))


def cuped(y, x):
    """Вычитает из y то, что предсказуемо по прошлому x. Среднее не меняется, разброс падает."""
    y, x = np.asarray(y, float), np.asarray(x, float)
    theta = np.cov(y, x)[0, 1] / x.var(ddof=1)
    return y - theta * (x - x.mean())


def bootstrap(a, b, rng, times: int = 2000) -> tuple[float, float]:
    """95 % интервал разницы средних без предположений о форме распределения."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    diffs = [rng.choice(b, len(b)).mean() - rng.choice(a, len(a)).mean() for _ in range(times)]
    return tuple(np.percentile(diffs, [2.5, 97.5]))


def holm(p_values) -> np.ndarray:
    """Поправка Холма: p-value, честные при нескольких сравнениях сразу."""
    p = np.asarray(p_values, float)
    order = p.argsort()
    adjusted = np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)).clip(max=1)
    out = np.empty_like(p)
    out[order] = adjusted
    return out
