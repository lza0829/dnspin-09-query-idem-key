"""09 同键幂等钉测试共用件：每例独立库、冻结时间、字节对拍助手。"""
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parent.parent.parent
_FIX = _REPO / "fixtures"


@pytest.fixture()
def 库(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    # 模块在 import 时已固化库路径，按测试库重定向
    import app.db as db

    monkeypatch.setattr(db, "数据目录", tmp_path / "data")
    monkeypatch.setattr(db, "库路径", tmp_path / "data" / "析钉.db")
    from app.modules import 同键幂等钉, 析钉栈

    c = db.连接()
    析钉栈.初始化(c)
    析钉栈.清场归零(c)
    # 清掉 seed 锚及其旁听账/缓存，测试自己控时开窗（避免真实时间污染样张）
    for t in ("问询池", "命中账", "正缓存格", "负缓存格"):
        c.execute(f"DELETE FROM {t}")
    c.commit()
    yield c
    c.close()


def 载夹具(名: str) -> dict:
    with open(_FIX / 名, encoding="utf-8") as f:
        return json.load(f)


def 规范化(行组: list[dict]) -> bytes:
    """与夹具同序列化：sort_keys + 两格缩进，保证逐字节对拍。"""
    return (
        json.dumps(行组, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")


def 双账行(c, 名键):
    """按名键过滤双账样张：同窗真钉问号 >= 2 即双账；正常必为空。"""
    return c.execute(
        "SELECT 名键, 窗世代, COUNT(*) AS 数 FROM 问询池 "
        "WHERE 名键=? AND 钉号 IS NOT NULL "
        "GROUP BY 名键, 窗世代 HAVING 数 >= 2",
        (名键,),
    ).fetchall()
