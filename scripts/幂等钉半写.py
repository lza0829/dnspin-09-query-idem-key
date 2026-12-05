"""幂等钉半写演练：造半写残钉 → 证明再灌被红拒、无假双账 → 清残 → 恢复绿。

用法：
    python scripts/幂等钉半写.py           # 临时库，跑完即弃
    python scripts/幂等钉半写.py --keep    # 对 backend/data/析钉.db 操作

职责边界：半写残钉的清理由本脚本负责（幂等钉模块只识别、只上报，不自动补账）。
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import app.db as db  # noqa: E402
from app.db import 连接  # noqa: E402
from app.modules import 同键幂等钉, 析钉栈  # noqa: E402

名键 = "ghost.gone"
现在 = 7000.0


def main() -> int:
    keep = "--keep" in sys.argv
    if not keep:
        tmp = tempfile.mkdtemp(prefix="dnspin_半写_")
        db.数据目录 = Path(tmp)
        db.库路径 = db.数据目录 / "析钉.db"

    c = 连接()
    try:
        析钉栈.初始化(c)
        析钉栈.清场归零(c)
        c.execute("DELETE FROM 问询池")
        c.commit()

        print("① 造半写残钉（问号行在、钉号空）")
        残 = 同键幂等钉.造半写残钉(c, 名键, 现在=现在)
        c.commit()
        print("  ", 残)

        print("② 拉起巡检：只报残钉，禁假双账")
        print("  ", 同键幂等钉.拉起检查(c))

        print("③ 同窗再灌必须红（错码：问询幂等破），且不新开问号")
        try:
            同键幂等钉.钉问询(c, 名键, 现在=现在 + 0.4)
            print("   红判据失败：未拒绝！")
            return 1
        except 同键幂等钉.幂等破 as e:
            print("  ", e)
        数 = c.execute(
            "SELECT COUNT(*) FROM 问询池 WHERE 名键=?", (名键,)
        ).fetchone()[0]
        print(f"   问询池行数={数}（期望 1）")
        if 数 != 1:
            return 1

        print("④ 清残")
        print("  ", 析钉栈.幂等清残(c))
        assert 同键幂等钉.拉起检查(c)["残钉"] == []

        print("⑤ 重新开窗恢复绿")
        新 = 析钉栈.开同窗(c, 名键, 现在=现在 + 同键幂等钉.窗长())
        print("  ", 新)
        assert 新["钉号"] and 新["钉号"].startswith(同键幂等钉.钉前缀)
        assert 析钉栈.析核对(c)["核对位"] == "通过"
        print("半写演练：绿（残钉清净，无假双账）")
        if not keep:
            print(f"临时库: {db.库路径}")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    raise SystemExit(main())
