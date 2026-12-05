"""点验②：异键新开（绿）。邻键钉禁串——不同名键各开各的钉。"""
from app.modules import 同键幂等钉, 析钉栈
from tests.conftest import 双账行

T = 1000.0


def test_异键新开可绿(库):
    r = 析钉栈.灌一撮问询(库, 3, 现在=T)
    行 = r["行"]
    assert [x["吞并"] for x in 行] == [False, False, False]
    钉集 = {x["名键"]: x["钉号"] for x in 行}
    assert len(set(钉集.values())) == 3          # 钉号互不相同
    # 邻键钉禁串：每颗钉的名键印只对应自己的键
    for x in 行:
        assert x["钉号"] == 同键幂等钉.成钉号(x["名键"], x["窗世代"])
    # 三个名键同处一个窗世代，各自一颗钉、一个问号
    池 = 库.execute(
        "SELECT 名键, COUNT(*) AS 数 FROM 问询池 "
        "WHERE 窗世代=? AND 钉号 IS NOT NULL GROUP BY 名键",
        (同键幂等钉.窗世代(T),),
    ).fetchall()
    assert {r["名键"]: r["数"] for r in 池} == {
        "svc.local": 1,
        "api.edge": 1,
        "ghost.gone": 1,
    }
    for 名键 in ("svc.local", "api.edge", "ghost.gone"):
        assert 双账行(库, 名键) == []
    # 各键各自再灌，全部吞并，不新增问号
    再 = 析钉栈.灌一撮问询(库, 3, 现在=T + 0.5)
    assert all(x["吞并"] for x in 再["行"])
    assert 库.execute("SELECT COUNT(*) FROM 问询池").fetchone()[0] == 3
