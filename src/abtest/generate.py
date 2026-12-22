"""Генератор теста: одна строка на человека (simulate) и сырые таблицы магазина (raw_tables).

    python -m abtest.generate      # пишет data/*.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

START = pd.Timestamp("2026-10-05")  # понедельник
DAYS, WINDOW, PRE_DAYS = 14, 7, 28
PLATFORMS = ["mobile_app", "mobile_web", "desktop"]
SHARE = np.array([0.50, 0.20, 0.30])
BASE = np.array([0.42, 0.30, 0.48])    # конверсия в A
LIFT = np.array([0.03, 0.04, 0.00])    # истинный эффект B: на компьютере его нет
CANCEL = np.array([0.06, 0.07])        # отмены в A и B
SIGMA = 0.6                            # разброс суммы заказа


def simulate(rng: np.random.Generator, n: int = 20_000, effect: bool = True) -> pd.DataFrame:
    """Люди с назначенной группой и исходом. p_a и p_b — их истинные вероятности купить."""
    platform = rng.choice(3, n, p=SHARE)
    activity = rng.normal(size=n)      # скрытая «любовь к покупкам»: связывает прошлое и исход
    p_a = np.clip(BASE[platform] + 0.06 * activity, 0.02, 0.95)
    p_b = np.clip(p_a + LIFT[platform] * effect, 0.02, 0.95)
    b = rng.integers(0, 2, n)
    cancel = CANCEL[b * effect]
    mu = 9.0 + 0.35 * activity         # медианный заказ около 8 100 тенге
    rate = 0.15 * np.exp(0.5 * activity)
    converted = rng.random(n) < np.where(b, p_b, p_a)
    is_old = rng.random(n) < 0.7
    df = pd.DataFrame({
        "user_id": np.arange(1, n + 1), "platform": np.array(PLATFORMS)[platform],
        "variant": np.where(b, "B", "A"), "converted": converted.astype(int),
        "day": rng.integers(0, DAYS, n),
        "n_orders": converted * (1 + rng.poisson(rate)),
        "n_pre": is_old * rng.poisson(np.exp(-0.4 + 0.7 * activity)),
        "mu": mu, "p_cancel": cancel, "p_a": p_a, "p_b": p_b,
    })
    df["revenue"], df["first_cancelled"] = _order_totals(rng, df, "n_orders", cancel)
    df["pre_revenue"], _ = _order_totals(rng, df, "n_pre", np.zeros(n))
    mean_order = np.exp(mu + SIGMA**2 / 2) * (1 + rate)
    df["ev_a"] = p_a * mean_order * (1 - CANCEL[0])
    df["ev_b"] = p_b * mean_order * (1 - CANCEL[int(effect)])
    return df


def _order_totals(rng, df, count, p_cancel):
    """Сумма неотменённых заказов человека и отменён ли первый."""
    owner = np.repeat(np.arange(len(df)), df[count])
    amount = np.round(np.exp(rng.normal(df.mu.to_numpy()[owner], SIGMA)))
    cancelled = rng.random(len(owner)) < p_cancel[owner]
    df.attrs[count] = pd.DataFrame({"owner": owner, "amount": amount, "cancelled": cancelled})
    first = np.r_[True, owner[1:] != owner[:-1]] if len(owner) else np.array([], bool)
    total = np.bincount(owner, amount * ~cancelled, len(df))
    return total, np.bincount(owner[first], cancelled[first], len(df)).astype(int)


def true_effects(users: pd.DataFrame) -> dict:
    """Настоящий эффект для этих людей. В реальном тесте его не знает никто."""
    return {"conversion": (users.p_b - users.p_a).mean(), "revenue": (users.ev_b - users.ev_a).mean(),
            "cancel": CANCEL[1] - CANCEL[0]}


def raw_tables(rng: np.random.Generator, u: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Таблицы, какими их отдал бы магазин, — вместе с обычным мусором."""
    n = len(u)
    secs = lambda lo, hi, size: pd.to_timedelta(rng.integers(lo, hi, size), unit="s")
    opened = START + pd.to_timedelta(u.day, unit="D") + secs(8 * 3600, 24 * 3600 - 1, n)

    # воронка: купившие прошли все шаги, остальные где-то остановились; в B форму бросают реже
    fill = u.converted.astype(bool) | (rng.random(n) < np.where(u.variant == "B", 0.58, 0.48))
    pay = u.converted.astype(bool) | (fill & (rng.random(n) < 0.35))
    steps = [("checkout_open", np.ones(n, bool), 0), ("details_filled", fill, 60),
             ("payment_started", pay, 120), ("order_paid", u.converted.astype(bool), 180)]
    events = pd.concat([pd.DataFrame({"user_id": u.user_id[m], "ts": opened[m] + pd.Timedelta(seconds=s), "event": e})
                        for e, m, s in steps])
    events = pd.concat([events, events.sample(frac=0.01, random_state=1)])      # дубли отправки

    post, pre = u.attrs["n_orders"], u.attrs["n_pre"]
    first = ~post.owner.duplicated()
    delay = np.where(first, 180, rng.integers(3600, WINDOW * 86400 - 3600, len(post)))
    orders = pd.concat([
        pd.DataFrame({"owner": post.owner, "created_at": opened.to_numpy()[post.owner] + pd.to_timedelta(delay, unit="s"),
                      "amount": post.amount, "cancelled": post.cancelled}),
        pd.DataFrame({"owner": pre.owner, "created_at": opened.to_numpy()[pre.owner] - secs(3600, PRE_DAYS * 86400 - 1, len(pre)),
                      "amount": pre.amount, "cancelled": pre.cancelled}),
    ])
    orders["user_id"] = u.user_id.to_numpy()[orders.owner]

    assigned = pd.DataFrame({"user_id": u.user_id, "variant": u.variant, "assigned_at": opened})
    retry = assigned[(assigned.variant == "B") & (rng.random(n) < 0.06)]        # новая страница иногда шлёт запись дважды
    both = assigned.sample(70, random_state=2)                                  # сменили устройство и попали в обе группы
    users = u[["user_id", "platform"]].assign(is_test=False)

    qa = pd.DataFrame({"user_id": np.arange(n + 1, n + 61), "platform": "desktop", "is_test": True})   # сотрудники
    qa_time = START + secs(0, DAYS * 86400, 60)
    qa_assigned = pd.DataFrame({"user_id": qa.user_id, "variant": "B", "assigned_at": qa_time})
    qa_orders = pd.DataFrame({"user_id": qa.user_id, "created_at": qa_time + pd.Timedelta(minutes=3), "amount": 1_000_000.0, "cancelled": False})
    qa_events = pd.concat([pd.DataFrame({"user_id": qa.user_id, "ts": qa_time, "event": e}) for e, *_ in steps])

    orders = pd.concat([orders[["user_id", "created_at", "amount", "cancelled"]], qa_orders]).sort_values("created_at", ignore_index=True)
    orders.insert(0, "order_id", orders.index + 1)
    return {
        "users": pd.concat([users, qa]),
        "assignments": pd.concat([assigned, retry.assign(assigned_at=retry.assigned_at + pd.Timedelta(seconds=2)),
                                  both.assign(variant=both.variant.map({"A": "B", "B": "A"}), assigned_at=both.assigned_at + pd.Timedelta(hours=5)),
                                  qa_assigned]).sort_values("assigned_at"),
        "events": pd.concat([events, qa_events]).sort_values("ts"),
        "orders": orders,
    }


def dataset(seed: int = 42):
    rng = np.random.default_rng(seed)
    users = simulate(rng)
    return users, raw_tables(rng, users)


if __name__ == "__main__":
    out = Path("data")
    out.mkdir(exist_ok=True)
    for name, table in dataset()[1].items():
        table.to_csv(out / f"{name}.csv", index=False)
        print(f"{name}: {len(table)} строк")
