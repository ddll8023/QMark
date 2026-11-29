"""ORM 声明基类，集中承载全部业务模型元数据。"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """所有业务表的声明基类，不在此文件导入业务模块。"""
