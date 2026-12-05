"""点验④：撕钉后再灌（红）。撕钉留问号空钉号，同窗再灌必拒；跨窗才能新开。"""
import pytest

from app.modules import 同键幂等钉, 析钉栈
from tests.conftest import 双账行

T = 1000.0
名键 = "svc.local"


def test_撕钉后再灌红(库):
    析钉栈.开同窗(库, 名键, 现在=T)
    r = 析钉栈.撕同窗钉(库, 名键, 现在=T + 0.1)
    assert r["撕"] == 1
    # 问号行还在、钉号空
    行 = 库.execute(
        "SELECT * FROM 问询池 WHERE 名键=? AND 窗世代=?",
        (名键, 同键幂等钉.窗世代(T)),
    ).fetchall()
    assert len(行) == 1 and 行[0]["钉号"] is None
    # 同窗再灌红
    with pytest.raises(同键幂等钉.幂等破) as ei:
        析钉栈.开同窗(库, 名键, 现在=T + 0.2)
    assert 同键幂等钉.错码 in str(ei.value)
    # 无钉却双问号即错：仍只有一行
    assert 库.execute(
        "SELECT COUNT(*) FROM 问询池 WHERE 名键=?", (名键,)
    ).fetchone()[0] == 1
    assert 双账行(库, 名键) == []
    # 清残后窗到期允许新开，且世代变更新钉号
    析钉栈.幂等清残(库)
    T2 = T + 同键幂等钉.窗长()
    新 = 析钉栈.开同窗(库, 名键, 现在=T2)
    assert 新["窗世代"] == 同键幂等钉.窗世代(T2)
    assert 新["钉号"] == 同键幂等钉.成钉号(名键, 新["窗世代"])
