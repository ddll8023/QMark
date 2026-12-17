#!/usr/bin/env python3
"""线上库结构一致性检查：把目标库反射出来，与当前代码模型逐表逐列比对。

部署前、以及改动任何 models.py 之后必须运行。脚本只读，不执行任何 DDL；
差异只报告，改库由人确认后手工执行。

用法：
    cd backend
    QMARK_DATABASE_URL='mysql+pymysql://qmark:<pw>@127.0.0.1:13306/qmark?charset=utf8mb4' \
      uv run python scripts/check_schema.py

退出码：0 = 无阻断项；1 = 存在阻断项或连接失败（不可直接部署）。

判据：
    阻断 —— 缺列、类型族不符、字符串长度不符、代码允许空值而线上 NOT NULL、
            线上缺唯一约束。任一项都会让代码在线上直接报错或静默丢失约束语义。
    警告 —— 代码 NOT NULL 而线上允许空值、默认值不一致、线上缺普通索引、
            线上多出唯一约束或多余表。不阻断，但需确认。
    信息 —— 线上缺表（启动时 create_all 会补建）、线上文本不限长等无需动作的差异。
"""

from __future__ import annotations

import os
import sys

from sqlalchemy import MetaData, UniqueConstraint, create_engine
from sqlalchemy import types as sa_types
from sqlalchemy.dialects.mysql import TINYINT as MySQLTINYINT

# 显式导入全部业务模型：Base 本身不导入业务模块，不导入则 Base.metadata 为空。
import qmark.modules.auth.models  # noqa: F401,E402
import qmark.modules.books.models  # noqa: F401,E402
import qmark.modules.categories.models  # noqa: F401,E402
import qmark.modules.documents.models  # noqa: F401,E402
import qmark.modules.questions.models  # noqa: F401,E402
from qmark.db.base import Base  # noqa: E402

# 时间默认值在各库的书写形式不同，统一归到 now，避免每次比对都误报。
_NOW_ALIASES = {"now", "now()", "current_timestamp", "current_timestamp()"}


def type_signature(col_type: object) -> tuple[str, int | None]:
    """把方言类型归一到可比对的族。

    MySQL 的 TEXT / MEDIUMTEXT 与 SQLite 的 TEXT 归为同一族；长度只对字符串有意义。
    MySQL 的 TINYINT(1) 是 Boolean 的线上载体，反射类型不是 sa.Boolean，需按 bool 族处理。
    """
    if isinstance(col_type, sa_types.Boolean) or (
        isinstance(col_type, MySQLTINYINT) and getattr(col_type, "display_width", None) == 1
    ):
        return ("bool", None)
    if isinstance(col_type, sa_types.String):
        return ("string", getattr(col_type, "length", None))
    if isinstance(col_type, sa_types.Integer):
        return ("int", None)
    if isinstance(col_type, sa_types.Numeric):
        return ("numeric", getattr(col_type, "precision", None))
    if isinstance(col_type, sa_types.DateTime):
        return ("datetime", None)
    if isinstance(col_type, sa_types.Date):
        return ("date", None)
    return (str(col_type).lower(), None)


def default_text(default: object) -> str:
    """把 server_default 归一为可比对文本：now 家族合并，字符串去掉引号。"""
    if default is None:
        return ""
    text = str(getattr(default, "arg", default)).strip().lower()
    if text in _NOW_ALIASES:
        return "now"
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        return text[1:-1]
    return text


def unique_keys(table: object) -> set[tuple[str, ...]]:
    """收集唯一键的列组合：UniqueConstraint 与唯一索引在 MySQL 里是同一件事。"""
    keys: set[tuple[str, ...]] = set()
    for constraint in table.constraints:  # type: ignore[attr-defined]
        if isinstance(constraint, UniqueConstraint):
            keys.add(tuple(column.name for column in constraint.columns))
    for index in table.indexes:  # type: ignore[attr-defined]
        if index.unique:
            keys.add(tuple(column.name for column in index.columns))
    return keys


def plain_indexes(table: object) -> set[tuple[str, ...]]:
    """收集非唯一索引的列组合。"""
    return {
        tuple(column.name for column in index.columns)
        for index in table.indexes  # type: ignore[attr-defined]
        if not index.unique
    }


def compare_columns(
    code_table: object,
    online_table: object,
    blocking: list[str],
    warnings: list[str],
    infos: list[str],
) -> None:
    """逐列比对类型族、字符串长度、可空性与默认值。"""
    online_columns = {column.name: column for column in online_table.columns}  # type: ignore[attr-defined]
    for column in code_table.columns:  # type: ignore[attr-defined]
        where = f"{code_table.name}.{column.name}"  # type: ignore[attr-defined]
        peer = online_columns.get(column.name)
        if peer is None:
            blocking.append(f"{where}: 线上缺列，需 ALTER TABLE ADD COLUMN")
            continue

        code_family, code_length = type_signature(column.type)
        peer_family, peer_length = type_signature(peer.type)
        if code_family != peer_family:
            blocking.append(f"{where}: 类型族不一致，代码 {code_family} / 线上 {peer_family}")
        elif code_family == "string" and code_length != peer_length:
            if code_length is not None and peer_length is not None:
                blocking.append(f"{where}: 字符串长度不一致，代码 {code_length} / 线上 {peer_length}")
            elif code_length is None:
                warnings.append(f"{where}: 代码为不限长文本，线上限长 {peer_length}，长内容会被截断")
            else:
                infos.append(f"{where}: 代码限长 {code_length}，线上为不限长文本")

        if column.nullable != peer.nullable:
            if column.nullable:
                blocking.append(f"{where}: 代码允许空值，线上 NOT NULL，写入 None 会报 1048")
            else:
                warnings.append(f"{where}: 代码 NOT NULL，线上允许空值")

        code_default = default_text(column.server_default)
        peer_default = default_text(peer.server_default)
        if code_default != peer_default:
            warnings.append(
                f"{where}: 默认值不一致，代码 {code_default or '无'} / 线上 {peer_default or '无'}"
            )


def compare_indexes(
    code_table: object,
    online_table: object,
    blocking: list[str],
    warnings: list[str],
) -> None:
    """比对唯一约束与普通索引的列组合。"""
    code_unique = unique_keys(code_table)
    peer_unique = unique_keys(online_table)
    for columns in sorted(code_unique - peer_unique):
        blocking.append(f"{code_table.name}{columns}: 线上缺唯一约束，业务去重会失效")  # type: ignore[attr-defined]
    for columns in sorted(peer_unique - code_unique):
        warnings.append(f"{code_table.name}{columns}: 线上多出唯一约束，可能挡住合法写入")  # type: ignore[attr-defined]
    for columns in sorted(plain_indexes(code_table) - plain_indexes(online_table)):
        warnings.append(f"{code_table.name}{columns}: 线上缺普通索引，查询会全表扫描")  # type: ignore[attr-defined]


def print_report(blocking: list[str], warnings: list[str], infos: list[str]) -> None:
    """按阻断 / 警告 / 信息三级输出，末尾重申不改库。"""
    print(f"=== 结构检查：阻断 {len(blocking)} / 警告 {len(warnings)} / 信息 {len(infos)} ===")
    for title, items in (("阻断", blocking), ("警告", warnings), ("信息", infos)):
        if not items:
            continue
        print(f"\n[{title}]")
        for item in items:
            print(f"  - {item}")
    if not (blocking or warnings or infos):
        print("\n结构与代码模型一致。")
    print("\n只报告不改库：DDL 由人确认后手工执行；缺表由服务启动时的 create_all 补建。")


def main() -> int:
    """读取目标库连接串，反射后与代码模型比对。"""
    url = os.environ.get("QMARK_DATABASE_URL", "").strip()
    if not url:
        print("未设置 QMARK_DATABASE_URL，先 export 目标库连接串；脚本不提供默认值。", file=sys.stderr)
        return 1

    try:
        engine = create_engine(url)
        online = MetaData()
        online.reflect(bind=engine)
    except Exception as exc:  # noqa: BLE001 连接层失败原因多样，原样透出比包装更有用
        print(f"连接或反射失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    blocking: list[str] = []
    warnings: list[str] = []
    infos: list[str] = []

    for table_name in sorted(Base.metadata.tables):
        code_table = Base.metadata.tables[table_name]
        online_table = online.tables.get(table_name)
        if online_table is None:
            infos.append(f"{table_name}: 线上缺表，create_all 会补建")
            continue
        compare_columns(code_table, online_table, blocking, warnings, infos)
        compare_indexes(code_table, online_table, blocking, warnings)

    for extra in sorted(set(online.tables) - set(Base.metadata.tables) - {"alembic_version"}):
        warnings.append(f"{extra}: 线上存在但代码已无对应表，确认是否为历史残留")

    print_report(blocking, warnings, infos)
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
