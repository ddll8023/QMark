"""数据库引擎、会话工厂与集中建表入口。"""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from qmark.core.config import get_database_url, log_sql
from qmark.db.base import Base

# 远程库必须主动探活：MySQL 默认 wait_timeout 8 小时，空闲连接被服务端回收后
# 首次使用会抛 OperationalError；recycle 早于该阈值，借出前 pre_ping 重连。
engine = create_engine(
    get_database_url(),
    pool_pre_ping=True,
    pool_recycle=280,
    # 只在 QMARK_LOG_SQL 打开时逐条打印，日常保持关闭。
    # hide_parameters 固定开启：参数里带文档正文、答案与口令哈希，不属于可落盘内容。
    echo=log_sql(),
    hide_parameters=True,
)


@event.listens_for(engine, "connect")
def _set_utc_session_timezone(dbapi_connection, _: object) -> None:
    """把会话时区固定为 UTC，与业务侧 datetime.now(timezone.utc) 写入一致。

    MySQL 的 now() 取服务器时区，不显式设置会让 created_at / updated_at
    与应用写入的 deleted_at / archived_at 相差一个时区，回收站与归档时间错位。
    SQLite 无会话时区概念（时间按字符串原样存取），跳过以免 SET 语句报语法错。
    """
    if engine.dialect.name != "mysql":
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("SET time_zone = '+00:00'")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    """按当前模型定义创建缺失的表，不改动也不删除已有表与数据。"""
    Base.metadata.create_all(bind=engine)
