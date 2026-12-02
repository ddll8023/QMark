"""鉴权模块的 HTTP 输入输出模型。"""

from pydantic import BaseModel, Field


class AuthStatusOut(BaseModel):
    """登录状态：initialized 决定前端显示设置页还是登录页，username 为空表示未登录。"""

    initialized: bool
    username: str | None = None


class AuthSetupRequest(BaseModel):
    """首次初始化账号的请求；用户名字符集限定，避免与后续路径或展示冲突。"""

    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    password: str = Field(min_length=8, max_length=128)


class AuthLoginRequest(BaseModel):
    """登录请求；不在这里校验强度，密码错误统一由服务层给同一文案。"""

    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)
