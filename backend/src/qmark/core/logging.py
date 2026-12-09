"""日志基础设施：handler、格式、轮转与保留策略集中在此，业务模块只取 logger。

输出到 stdout，另可由 QMARK_LOG_FILE 追加一份按天轮转的文件；文件保留天数由
QMARK_LOG_RETENTION_DAYS 控制。删除规则只在本模块维护，避免各模块自建 handler
造成重复输出与格式漂移；业务代码不得自行 addHandler。
"""

import json
import logging
import os
import re
import sys
from contextvars import ContextVar
from datetime import datetime, timedelta
from logging import LogRecord
from logging.handlers import TimedRotatingFileHandler
from typing import Any

from qmark.core import config

# 请求级关联标识：中间件写入，filter 注入每条记录，业务代码无需显式传参。
request_id_var: ContextVar[str] = ContextVar("qmark_request_id", default="-")

# 轮转文件的后缀形如 2026-12-09；其他文件一律不碰，避免误删同目录下的人工备份。
_DATE_SUFFIX = re.compile(r"\d{4}-\d{2}-\d{2}")

# LogRecord 自带属性：JSON 输出时排除，其余视为调用方通过 extra 传入的诊断字段。
# color_message 是 uvicorn 给终端着色用的 ANSI 副本，进日志只会变成转义乱码。
_STANDARD_KEYS = frozenset(LogRecord("", 0, "", 0, "", (), None).__dict__) | {
    "message",
    "asctime",
    "request_id",
    "color_message",
}


def get_logger(name: str) -> logging.Logger:
    """取模块 logger；handler 由 setup_logging 统一挂载。"""
    return logging.getLogger(name)


def setup_logging() -> None:
    """应用导入期调用一次：挂载 handler、校准第三方 logger，重复调用不叠加输出。"""
    root = logging.getLogger()
    _reset_handlers(root)

    formatter: logging.Formatter = (
        _JsonFormatter() if config.log_format() == "json" else _TextFormatter()
    )
    request_filter = _RequestIdFilter()

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(formatter)
    stream.addFilter(request_filter)
    root.addHandler(stream)

    log_path = config.log_file()
    if log_path:
        os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
        file_handler = RetentionFileHandler(log_path, retention_days=config.log_retention_days())
        file_handler.setFormatter(formatter)
        file_handler.addFilter(request_filter)
        root.addHandler(file_handler)

    root.setLevel(config.log_level())

    # uvicorn 自带的 handler 会与根 handler 重复输出，统一收归根 logger；
    # 访问日志改由中间件输出（带 request_id 与耗时），这里直接关掉 uvicorn 的 access 行。
    # 级别留 NOTSET：由根级别统一约束，否则 QMARK_LOG_LEVEL=WARNING 也压不住启动 INFO。
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        _reset_handlers(logger)
        logger.propagate = True
        logger.setLevel(logging.NOTSET)
    error_logger = logging.getLogger("uvicorn.error")
    error_logger.addFilter(_DuplicateASGIErrorFilter())
    access_logger = logging.getLogger("uvicorn.access")
    _reset_handlers(access_logger)
    access_logger.propagate = False

    # SQL 只在 QMARK_LOG_SQL 打开时由 engine echo 触发。SQLAlchemy 会在 create_engine(echo=True)
    # 时给实例 logger 挂一个自带 handler，不清掉就会与根 handler 重复输出且格式不同，
    # 因此按前缀清掉整棵 sqlalchemy logger 树的 handler，让记录统一走根 handler。
    for name, logger in list(logging.Logger.manager.loggerDict.items()):
        if not isinstance(logger, logging.Logger):
            continue
        if name != "sqlalchemy" and not name.startswith("sqlalchemy."):
            continue
        _reset_handlers(logger)
        logger.propagate = True


def _reset_handlers(logger: logging.Logger) -> None:
    """清空既有 handler，避免热重载或重复调用把同一行写多次。"""
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def _diagnostics(record: LogRecord) -> dict[str, Any]:
    """收集调用方通过 extra 传入的诊断字段，值为空的不输出。"""
    return {
        key: value
        for key, value in record.__dict__.items()
        if key not in _STANDARD_KEYS and not key.startswith("_") and value is not None
    }


def _single_line(value: str) -> str:
    """文本格式里把换行转义：上传文件名等外部输入不得伪造出额外的日志行。"""
    return value.replace("\r", "\\r").replace("\n", "\\n")


class _DuplicateASGIErrorFilter(logging.Filter):
    """丢弃 uvicorn 的重复堆栈。

    未捕获异常已由 Exception handler 带 request_id 记过一次，Starlette 随后仍会把异常
    重新抛出，uvicorn 再打一遍同样的 traceback；保留两处只会让错误计数与文件占用翻倍。
    """

    def filter(self, record: LogRecord) -> bool:
        return not str(record.msg).startswith("Exception in ASGI application")


class _RequestIdFilter(logging.Filter):
    """把当前请求 id 注入每条记录，业务日志不必逐处传参。

    调用方显式传了 request_id 时以显式值为准：未捕获异常由最外层 ServerErrorMiddleware
    处理，此时中间件已复位 contextvar，只能靠 request.state 回填。
    """

    def filter(self, record: LogRecord) -> bool:
        if not hasattr(record, "request_id"):
            record.request_id = request_id_var.get()
        return True


class _TextFormatter(logging.Formatter):
    """本地时间（带时区）、级别、logger、request_id 与消息拼成单行，便于直接阅读。"""

    def format(self, record: LogRecord) -> str:
        stamp = datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="milliseconds")
        line = (
            f"{stamp} {record.levelname:<7} {record.name} "
            f"[{getattr(record, 'request_id', '-')}] {_single_line(record.getMessage())}"
        )
        extras = _diagnostics(record)
        if extras:
            pairs = " ".join(f"{key}={_single_line(str(value))}" for key, value in extras.items())
            line = f"{line} {pairs}"
        if record.exc_info:
            line = f"{line}\n{self.formatException(record.exc_info)}"
        return line


class _JsonFormatter(logging.Formatter):
    """单行 JSON，供线上采集；extra 字段自动并入，不需要逐个登记。"""

    def format(self, record: LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
        }
        payload.update(_diagnostics(record))
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


class RetentionFileHandler(TimedRotatingFileHandler):
    """按天轮转并按天数保留的文件 handler。

    标准库的 backupCount 只能按「份数」删，无法表达「含当天共 N 天」，故关掉它的删除逻辑，
    删除规则只由 _prune 维护。进程停机期间不会轮转，旧文件会留到下一次零点，因此初始化
    时也执行一次，补齐这段缺口。
    """

    def __init__(self, filename: str, *, retention_days: int) -> None:
        self._retention_days = max(1, retention_days)
        super().__init__(filename, when="midnight", backupCount=0, encoding="utf-8", delay=True)
        self._prune()

    def doRollover(self) -> None:
        """零点轮转后立即清理过期文件，日常删除不依赖外部定时任务。"""
        super().doRollover()
        self._prune()

    def _prune(self) -> None:
        """删除日期后缀早于保留窗口的轮转文件；名称无法识别的文件保持原样。"""
        directory = os.path.dirname(os.path.abspath(self.baseFilename))
        prefix = os.path.basename(self.baseFilename) + "."
        try:
            names = os.listdir(directory)
        except OSError:
            # 目录不可读或未挂载时直接跳过：清理是附加动作，不能连累应用启动。
            return
        cutoff = datetime.now().date() - timedelta(days=self._retention_days - 1)
        for name in names:
            if not name.startswith(prefix):
                continue
            suffix = name[len(prefix):]
            if not _DATE_SUFFIX.fullmatch(suffix):
                continue
            try:
                day = datetime.strptime(suffix, "%Y-%m-%d").date()
            except ValueError:
                continue
            if day >= cutoff:
                continue
            try:
                os.remove(os.path.join(directory, name))
            except OSError:
                # 删除失败不阻断启动：下次轮转会重新尝试，权限问题不该让应用起不来。
                pass
