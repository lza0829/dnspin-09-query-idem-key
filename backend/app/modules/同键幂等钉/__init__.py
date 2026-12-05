"""同键幂等钉（09）。

物化选型（二选一，已定甲案，禁止双写）：
  甲案（本实现）：问询池行内钉窗——窗世代、钉号直接落在问询池行上，
                  唯一索引兜底；并发同键 INSERT 撞约束即转吞并。
  乙案（不实现）：旁路幂等册——另立册表记录键/窗/钉。本工程刻意不落库、
                  不暴露菜单，旁路菜单顶替不了幂等水位，且严禁与甲案双写。

不变量：
  * 同一幂等窗内，同名键第二次灌只吞并，绝不新开问号；
  * 钉里有名键、窗世代、钉号（前缀“幂钉”）；
  * 灌与钉同成败：问号行与钉号随主链同一事务提交；半写残钉拉起后只红不补账；
  * 窗世代变更必须换新钉号；窗到期允许新开；
  * 问询池主写，命中账旁听（仅首灌写账，吞并不写），正缓存格对本模块只读；
  * 寿期扫只扫缓存格，不介入幂等窗；权威源本场景旁听。
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
import time

错码 = "问询幂等破"
钉前缀 = "幂钉"
种子键 = "svc.local"


class 幂等破(ValueError):
    """所有幂等违例统一携带错码“问询幂等破”。"""

    def __init__(self, 详情: str):
        super().__init__(f"{错码}：{详情}")


def 窗长() -> float:
    return float(os.environ.get("幂等窗秒", "2.0"))


def _名键印(名键: str) -> str:
    return hashlib.sha256(名键.encode("utf-8")).hexdigest()[:8]


def 窗世代(ts: float) -> int:
    return int(ts // 窗长())


def 成钉号(名键: str, 世代: int) -> str:
    # 窗世代进钉号：世代变更必然换新钉号；名键印进钉号：邻键钉不可串。
    return f"{钉前缀}-{世代:04d}-{_名键印(名键)}"


def 成问号(名键: str, ts: float) -> str:
    return f"问-{int(ts)}-{_名键印(名键)}"


def 初始化(c) -> None:
    """问询池行内钉窗迁移：窗世代列、钉号列、两枚唯一索引一次加。"""
    列 = {r["name"] for r in c.execute("PRAGMA table_info(问询池)")}
    if "窗世代" not in 列:
        c.execute("ALTER TABLE 问询池 ADD COLUMN 窗世代 INTEGER")
    if "钉号" not in 列:
        c.execute("ALTER TABLE 问询池 ADD COLUMN 钉号 TEXT")
    # 钉号全局唯一（仅约束真钉，残钉 NULL 不占号）
    c.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_问询池_钉号 "
        "ON 问询池(钉号) WHERE 钉号 IS NOT NULL"
    )
    # 同名键同窗世代至多一颗真钉——双账在数据库层就插不进来
    c.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_问询池_名键世代 "
        "ON 问询池(名键, 窗世代) WHERE 钉号 IS NOT NULL"
    )
    c.commit()


def _now(现在: float | None) -> float:
    return time.time() if 现在 is None else float(现在)


def _同窗行(c, 名键: str, 世代: int):
    return c.execute(
        "SELECT * FROM 问询池 WHERE 名键=? AND 窗世代=? "
        "ORDER BY 钉号 IS NULL, 钉号",
        (名键, 世代),
    ).fetchall()


def _验钉(行, 名键: str, 世代: int) -> None:
    钉 = 行["钉号"]
    期望 = 成钉号(名键, 世代)
    if 钉 is None:
        raise 幂等破(f"名键[{名键}]窗{世代}钉号残缺（半写/撕钉），禁开第二问号")
    # 动画帧号之类冒充钉号：前缀或形制不符，整拒。
    if not isinstance(钉, str) or not 钉.startswith(钉前缀) or 钉 != 期望:
        raise 幂等破(f"钉号冒充：{钉!r} 不符期望 {期望!r}")


def 钉问询(c, 名键: str, 现在: float | None = None) -> tuple[dict, bool]:
    """同窗同键返回 (锚行, 吞并=True)；首灌落钉返回 (新行, False)。

    半写残钉、撕钉空号、冒充钉号一律抛 幂等破（错码：问询幂等破），
    绝不补开第二问号制造假双账。
    """
    ts = _now(现在)
    世代 = 窗世代(ts)
    行组 = _同窗行(c, 名键, 世代)
    if 行组:
        if len(行组) > 1:
            raise 幂等破(f"名键[{名键}]窗{世代}出现{len(行组)}行，双账嫌疑")
        行 = 行组[0]
        _验钉(行, 名键, 世代)
        return dict(行), True
    钉 = 成钉号(名键, 世代)
    问号 = 成问号(名键, ts)
    try:
        c.execute(
            "INSERT INTO 问询池(问号,名键,态,入时,窗世代,钉号) "
            "VALUES(?,?,?,?,?,?)",
            (问号, 名键, "待", ts, 世代, 钉),
        )
    except sqlite3.IntegrityError:
        # 并发对撞：对家已落钉，重读后走吞并，不留第二个问号。
        行组 = _同窗行(c, 名键, 世代)
        if not 行组:
            raise 幂等破(f"名键[{名键}]窗{世代}撞约束后无锚可读")
        行 = 行组[0]
        _验钉(行, 名键, 世代)
        return dict(行), True
    新行 = c.execute(
        "SELECT * FROM 问询池 WHERE 问号=?", (问号,)
    ).fetchone()
    return dict(新行), False


def 撕钉(c, 名键: str, 现在: float | None = None) -> dict:
    """摘掉当前窗锚钉（钉号置空，问号行保留）；再灌同窗必须红。"""
    ts = _now(现在)
    世代 = 窗世代(ts)
    cur = c.execute(
        "UPDATE 问询池 SET 钉号=NULL WHERE 名键=? AND 窗世代=? AND 钉号 IS NOT NULL",
        (名键, 世代),
    )
    return {"ok": True, "撕": cur.rowcount, "名键": 名键, "窗世代": 世代}


def 造半写残钉(c, 名键: str, 现在: float | None = None) -> dict:
    """测试/演练用：模拟问号行已写、钉号半写落空的残态。"""
    ts = _now(现在)
    世代 = 窗世代(ts)
    问号 = 成问号(名键, ts)
    c.execute(
        "INSERT INTO 问询池(问号,名键,态,入时,窗世代,钉号) "
        "VALUES(?,?,?,?,?,NULL)",
        (问号, 名键, "待", ts, 世代),
    )
    return {"ok": True, "问号": 问号, "名键": 名键, "窗世代": 世代, "钉号": None}


def 拉起检查(c) -> dict:
    """启动/拉起巡检：报残钉，不自动补账、不自动删，禁假双账。"""
    残 = c.execute(
        "SELECT 名键, 窗世代, COUNT(*) AS 数 FROM 问询池 "
        "WHERE 钉号 IS NULL GROUP BY 名键, 窗世代"
    ).fetchall()
    return {"ok": True, "残钉": [dict(r) for r in 残]}


def 清残(c) -> dict:
    """清残：删掉所有半写/撕钉留下的空号行（scripts/幂等钉半写.py 调用）。"""
    cur = c.execute("DELETE FROM 问询池 WHERE 钉号 IS NULL")
    return {"ok": True, "清残行数": cur.rowcount}


def 最新世代(c) -> int | None:
    r = c.execute("SELECT MAX(窗世代) AS m FROM 问询池").fetchone()
    return r["m"] if r and r["m"] is not None else None


def 概览(c) -> dict:
    """幂等水位：真钉数、当前窗残钉数、开同窗名键数。"""
    真钉 = c.execute(
        "SELECT COUNT(*) FROM 问询池 WHERE 钉号 IS NOT NULL"
    ).fetchone()[0]
    顶世代 = 最新世代(c)
    残钉 = 0
    同窗键 = 0
    if 顶世代 is not None:
        残钉 = c.execute(
            "SELECT COUNT(*) FROM 问询池 WHERE 钉号 IS NULL AND 窗世代=?",
            (顶世代,),
        ).fetchone()[0]
        同窗键 = c.execute(
            "SELECT COUNT(DISTINCT 名键) FROM 问询池 WHERE 窗世代=?",
            (顶世代,),
        ).fetchone()[0]
    return {"幂钉": 真钉, "残钉": 残钉, "同窗键": 同窗键, "顶世代": 顶世代}


def 齐(c) -> bool:
    """核对位用：无残钉、无冒钉即齐（双行由唯一索引在库内层杜绝）。"""
    if c.execute("SELECT COUNT(*) FROM 问询池 WHERE 钉号 IS NULL").fetchone()[0]:
        return False
    for r in c.execute(
        "SELECT 名键, 窗世代, 钉号 FROM 问询池 WHERE 钉号 IS NOT NULL"
    ).fetchall():
        if r["钉号"] != 成钉号(r["名键"], r["窗世代"]):
            return False
    return True


def 样张(c, 名键: str) -> list[dict]:
    """验收样张投影：按名键过滤后的稳定字段，供字节对拍。"""
    行 = c.execute(
        "SELECT 名键,窗世代,钉号,态,问号 FROM 问询池 "
        "WHERE 名键=? ORDER BY 窗世代, 问号",
        (名键,),
    ).fetchall()
    return [dict(r) for r in 行]


def 钉号链(c, 名键: str) -> list[dict]:
    """幂等窗审计：按名键过滤的窗世代→钉号链，跨窗换新钉号可逐环追溯。"""
    行 = c.execute(
        "SELECT 窗世代, 钉号, 问号 FROM 问询池 "
        "WHERE 名键=? ORDER BY 窗世代",
        (名键,),
    ).fetchall()
    return [dict(r) for r in 行]
