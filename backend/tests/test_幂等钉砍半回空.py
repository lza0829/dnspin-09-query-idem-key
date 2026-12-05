"""点验③：幂等钉砍半回空（红→清残→恢复绿）。

半写钉拉起禁假双账：问号行在、钉号空，再灌必须带错码“问询幂等破”，
绝不补开第二问号；动画帧号冒充钉号整拒；清残后才可重新开窗。
"""
import pytest

from app.modules import 同键幂等钉, 析钉栈
from tests.conftest import 载夹具, 规范化, 双账行

T = 1000.0
名键 = "svc.local"


def test_幂等钉砍半回空(库):
    # 制造半写残钉（问号已落、钉号半写落空）
    残 = 同键幂等钉.造半写残钉(库, 名键, 现在=T)
    库.commit()
    assert 残["钉号"] is None
    # 夹具 idem_key_torn 与残态样张字节一致
    夹具 = 载夹具("idem_key_torn.json")
    assert 规范化(同键幂等钉.样张(库, 名键)) == 规范化(夹具["样张"])
    # 拉起巡检只报残钉，不自动补账
    巡检 = 同键幂等钉.拉起检查(库)
    assert {r["名键"] for r in 巡检["残钉"]} == {名键}
    # 再灌红：错码“问询幂等破”，且没有第二个问号
    with pytest.raises(同键幂等钉.幂等破) as ei:
        同键幂等钉.钉问询(库, 名键, 现在=T + 0.3)
    assert 同键幂等钉.错码 in str(ei.value)
    assert 库.execute(
        "SELECT COUNT(*) FROM 问询池 WHERE 名键=?", (名键,)
    ).fetchone()[0] == 1
    assert 双账行(库, 名键) == []
    # 核对位转未齐
    k = 析钉栈.析核对(库)
    assert k["核对位"] == "未齐" and k["幂等齐"] is False and k["残钉"] >= 1

    # 清残：半写脚本负责清残
    r = 析钉栈.幂等清残(库)
    assert r["清残行数"] == 1
    # 清完重新开窗可绿
    新 = 析钉栈.开同窗(库, 名键, 现在=T + 0.6)
    assert 新["ok"] and 新["钉号"] is not None
    assert 析钉栈.析核对(库)["核对位"] == "通过"


def test_动画帧号冒充钉号整拒(库):
    析钉栈.开同窗(库, 名键, 现在=T)
    世代 = 同键幂等钉.窗世代(T)
    # 直接把钉号篡成动画帧号形制（无“幂钉”前缀、与期望钉号不符）
    库.execute(
        "UPDATE 问询池 SET 钉号=? WHERE 名键=? AND 窗世代=?",
        ("frame-000042", 名键, 世代),
    )
    库.commit()
    with pytest.raises(同键幂等钉.幂等破) as ei:
        同键幂等钉.钉问询(库, 名键, 现在=T + 0.2)
    assert "钉号冒充" in str(ei.value)
    # 邻键钉号拿来串也一样拒
    库.execute(
        "UPDATE 问询池 SET 钉号=? WHERE 名键=? AND 窗世代=?",
        (同键幂等钉.成钉号("api.edge", 世代), 名键, 世代),
    )
    库.commit()
    with pytest.raises(同键幂等钉.幂等破):
        同键幂等钉.钉问询(库, 名键, 现在=T + 0.2)


def test_无钉双问号即错(库):
    # 残钉（钉号空）行已经一颗，再造第二颗同窗空号：无钉却双问号，必须红
    同键幂等钉.造半写残钉(库, 名键, 现在=T)
    库.execute(
        "INSERT INTO 问询池(问号,名键,态,入时,窗世代,钉号) "
        "VALUES(?,?,?,?,?,NULL)",
        ("问-第二颗", 名键, "待", T, 同键幂等钉.窗世代(T)),
    )
    库.commit()
    with pytest.raises(同键幂等钉.幂等破) as ei:
        同键幂等钉.钉问询(库, 名键, 现在=T + 0.1)
    assert 同键幂等钉.错码 in str(ei.value)
    # 核对位未齐，且绝不自动补钉
    assert 析钉栈.析核对(库)["核对位"] == "未齐"


def test_双真钉被唯一索引库内拒绝(库):
    import sqlite3

    析钉栈.开同窗(库, 名键, 现在=T)
    世代 = 同键幂等钉.窗世代(T)
    # 绕过模块直接插第二颗同窗真钉：唯一索引必须拦下，双账进不了库
    with pytest.raises(sqlite3.IntegrityError):
        库.execute(
            "INSERT INTO 问询池(问号,名键,态,入时,窗世代,钉号) "
            "VALUES(?,?,?,?,?,?)",
            ("问-强插", 名键, "待", T, 世代, 同键幂等钉.成钉号(名键, 世代)),
        )
    库.rollback()
    assert 双账行(库, 名键) == []
