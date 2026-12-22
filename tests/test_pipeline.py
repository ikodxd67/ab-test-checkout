"""SQL на сырых таблицах с мусором должен вернуть ровно то, что заложил генератор."""
import pandas as pd
import pytest

from abtest.generate import dataset
from abtest.load import connect, sql


@pytest.fixture(scope="module")
def world():
    users, raw = dataset()
    return users, raw, connect(raw)


def test_metrics_match_generator(world):
    users, raw, con = world
    got = con.table("user_metrics").df().set_index("user_id")
    variants = raw["assignments"].groupby("user_id").variant.nunique()
    want = users.set_index("user_id").drop(index=variants[variants > 1].index)
    assert list(got.index) == list(want.index)          # ни тестовых, ни попавших в обе группы, ни дублей
    for col in ("variant", "platform", "converted", "first_cancelled", "revenue", "pre_revenue"):
        pd.testing.assert_series_equal(got[col], want[col], check_dtype=False)


def test_garbage_is_really_there(world):
    found = dict(world[2].sql(sql("quality")).fetchall())
    assert found["люди в обеих группах"] == 70 and found["тестовые аккаунты"] == 60
    assert found["повторные записи о назначении"] > 300 and found["дубли событий"] > 100
    assert found["назначения без человека в users"] == found["дни теста без назначений"] == 0


def test_funnel_ends_with_conversion(world):
    con = world[2]
    funnel = con.sql(sql("funnel")).df()
    paid = con.sql("SELECT variant, sum(converted) n FROM user_metrics GROUP BY variant ORDER BY variant").df()
    assert list(funnel.order_paid) == list(paid.n)
    assert (funnel.iloc[:, 1:].diff(axis=1).iloc[:, 1:] <= 0).all(axis=None)


def test_same_seed_same_data():
    for name, table in dataset()[1].items():
        pd.testing.assert_frame_equal(table, dataset()[1][name])
