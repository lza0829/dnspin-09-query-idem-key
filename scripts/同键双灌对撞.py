"""同键双灌对撞：两个真线程同时灌同一名键，池里只许留一个问号。

用法：
    python scripts/同键双灌对撞.py            # 临时库，跑完即弃
    python scripts/同键双灌对撞.py --keep     # 保留库（backend/data/析钉.db）

成败判据（任一不满足即非零退出）：
  * 两线程里恰有一个“首灌”、一个“幂等吞并”（或撞唯一索引后吞并）；
  * 问询池按名键过滤后该窗只有 1 行、1 颗真钉，双账样张为空；
  * 命中账旁听只写 1 行。
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import app.db as db  # noqa: E402
from app.db import 连接  # noqa: E402
from app.modules import 同键幂等钉, 析钉栈  # noqa: E402

名键 = "svc.local"
现在 = 5000.0
栅栏 = threading.Barrier(2)
结果 = []


def _一线(序号: int) -> None:
    c = 连接()  # 每线程独立连接，真并发
    try:
        栅栏.wait()
        try:
            行 = 析钉栈._灌单键(c, 名键, 现在)
            c.commit()
            结果.append((序号, "ok", 行["吞并"], 行["钉号"]))
        except 同键幂等钉.幂等破 as e:
            c.rollback()
            结果.append((序号, "幂等破", str(e)))
    finally:
        c.close()


def main() -> int:
    keep = "--keep" in sys.argv
    if not keep:
        tmp = tempfile.mkdtemp(prefix="dnspin_撞_")
        db.数据目录 = __import__("pathlib").Path(tmp)
        db.库路径 = db.数据目录 / "析钉.db"

    c = 连接()
    析钉栈.初始化(c)
    析钉栈.清场归零(c)
    c.execute("DELETE FROM 问询池")
    c.execute("DELETE FROM 命中账")
    c.commit()
    c.close()

    t1 = threading.Thread(target=_一线, args=(1,))
    t2 = threading.Thread(target=_一线, args=(2,))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    c = 连接()
    try:
        世代 = 同键幂等钉.窗世代(现在)
        池 = c.execute(
            "SELECT * FROM 问询池 WHERE 名键=? AND 窗世代=?",
            (名键, 世代),
        ).fetchall()
        双账 = c.execute(
            "SELECT 名键, 窗世代, COUNT(*) AS 数 FROM 问询池 "
            "WHERE 名键=? AND 钉号 IS NOT NULL GROUP BY 名键, 窗世代 "
            "HAVING 数 >= 2",
            (名键,),
        ).fetchall()
        账 = c.execute(
            "SELECT COUNT(*) FROM 命中账 WHERE 名键=?", (名键,)
        ).fetchone()[0]
    finally:
        c.close()

    print(f"线程结果: {结果}")
    print(f"同窗问询池行数: {len(池)}（期望 1）")
    print(f"双账样张: {[dict(r) for r in 双账]}（期望空）")
    print(f"命中账旁听行: {账}（期望 1）")

    ok = (
        len(池) == 1
        and 池[0]["钉号"] is not None
        and len(双账) == 0
        and 账 == 1
        and len(结果) == 2
        and sorted("吞" if r[2] else "首" for r in 结果 if r[1] == "ok")
        == ["吞", "首"]  # 恰一首一吞
    )
    print("对撞结果:", "绿（只留一个问号）" if ok else "红（双账/异常）")
    if not keep:
        print(f"临时库: {db.库路径}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
