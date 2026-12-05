"""点验①：同窗二次吞并（绿）。同一幂等窗内第二次灌不得新开问号。"""
from app.modules import 同键幂等钉, 析钉栈
from tests.conftest import 双账行, 载夹具, 规范化

T = 1000.0
名键 = "svc.local"


def test_同窗二次吞并(库):
    r1 = 析钉栈.灌一撮问询(库, 1, 现在=T)
    assert r1["ok"] and r1["行"][0]["吞并"] is False
    # 同窗二次灌：吞并，不新开问号
    r2 = 析钉栈.灌一撮问询(库, 1, 现在=T + 0.5)
    行 = r2["行"][0]
    assert 行["吞并"] is True
    assert 行["命中态"] == "幂等吞并"
    assert 行["钉号"] == r1["行"][0]["钉号"]
    assert 行["窗世代"] == r1["行"][0]["窗世代"]

    # 核对位看：名键、钉有无、问号数、窗世代
    池 = 库.execute(
        "SELECT * FROM 问询池 WHERE 名键=?", (名键,)
    ).fetchall()
    assert len(池) == 1                      # 只有一个问号
    assert 池[0]["钉号"] is not None        # 钉在
    assert 池[0]["窗世代"] == 同键幂等钉.窗世代(T)
    assert 池[0]["钉号"].startswith(同键幂等钉.钉前缀)
    # 命中账旁听：吞并不写第二账
    账 = 库.execute(
        "SELECT COUNT(*) FROM 命中账 WHERE 名键=?", (名键,)
    ).fetchone()[0]
    assert 账 == 1
    # 双账样张按名键过滤必须空
    assert 双账行(库, 名键) == []


def test_幂钉09样张按名键过滤字节对拍(库):
    析钉栈.灌一撮问询(库, 1, 现在=T)
    # 跨窗再灌：窗世代变更必须换新钉号
    析钉栈.灌一撮问询(库, 1, 现在=T + 同键幂等钉.窗长())
    夹具 = 载夹具("idem_key_ok.json")
    实样 = 同键幂等钉.样张(库, 夹具["名键"])
    assert 规范化(实样) == 规范化(夹具["样张"])


def test_灌与钉同成败回滚无残问号(库):
    # 钉已落、后续主链失败：整体回滚，问号与钉同生共死，不留孤问号
    锚, 吞并 = 同键幂等钉.钉问询(库, 名键, 现在=T)
    assert 吞并 is False
    库.rollback()  # 模拟主链异常回滚
    assert 库.execute(
        "SELECT COUNT(*) FROM 问询池 WHERE 问号=?", (锚["问号"],)
    ).fetchone()[0] == 0
    # 回滚后同窗再灌仍是首灌（无残钉、可绿）
    新, 再吞 = 同键幂等钉.钉问询(库, 名键, 现在=T + 0.1)
    assert 再吞 is False and 新["钉号"] is not None
    库.rollback()
