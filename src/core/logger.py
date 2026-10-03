import logging
import sys
from functools import wraps
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, TextIO

import structlog
from asgi_correlation_id.context import correlation_id
from fastapi import FastAPI
from pythonjsonlogger.json import JsonFormatter


# ── Stream handler ─────────────────────────────────────────────────────────────

class StreamHandler(logging.StreamHandler):
    def __init__(
        self,
        stream: TextIO = sys.stdout,
        formatter: logging.Formatter | None = None,
    ) -> None:
        super().__init__(stream)
        if formatter:
            self.setFormatter(formatter)


# ── Shared processor: inject correlation ID ────────────────────────────────────

def add_correlation_id(
    _logger: structlog.stdlib.BoundLogger,
    _method_name: str,
    event_dict: structlog.typing.EventDict,
) -> structlog.typing.EventDict:
    if request_id := correlation_id.get():
        event_dict['request_id'] = request_id
    return event_dict


# ── Pretty console renderer (dev mode) ────────────────────────────────────────

_LEVEL_COLORS = {
    'critical': '\033[1;31m',  # bold red
    'error':    '\033[31m',    # red
    'warning':  '\033[33m',    # yellow
    'info':     '\033[32m',    # green
    'debug':    '\033[36m',    # cyan
}
_RESET = '\033[0m'
_DIM   = '\033[2m'
_BOLD  = '\033[1m'


def _pretty_console_renderer(
    _logger: Any,
    _method_name: str,
    event_dict: structlog.typing.EventDict,
) -> str:
    timestamp = event_dict.pop('timestamp', '')
    level     = event_dict.pop('level', 'info').lower()
    logger    = event_dict.pop('logger', '')
    message   = str(event_dict.pop('event', ''))

    event_dict.pop('exc_info', None)
    event_dict.pop('stack_info', None)

    color     = _LEVEL_COLORS.get(level, '')
    level_tag = f'{color}{level.upper():>8}{_RESET}'
    ts_part   = f'{_DIM}{timestamp}{_RESET}'
    name_part = f'{_DIM}{logger}{_RESET}'
    msg_part  = f'{_BOLD}{message}{_RESET}'

    extras = ''
    if event_dict:
        pairs = '  '.join(
            f'{_DIM}{k}{_RESET}={color}{v}{_RESET}'
            for k, v in event_dict.items()
        )
        extras = f'  {pairs}'

    return f'{ts_part}  {level_tag}  {name_part}  {msg_part}{extras}'


# ── Processor chains ───────────────────────────────────────────────────────────

# Dev: human-readable colored output
_console_processors: list[Any] = [
    structlog.stdlib.filter_by_level,
    structlog.stdlib.add_logger_name,
    structlog.stdlib.add_log_level,
    add_correlation_id,
    structlog.processors.TimeStamper(fmt='%H:%M:%S', utc=False),
    structlog.processors.StackInfoRenderer(),
    structlog.processors.format_exc_info,
    structlog.processors.UnicodeDecoder(),
    _pretty_console_renderer,
]

# Prod: JSON output for log aggregators
_json_processors: list[Any] = [
    structlog.stdlib.filter_by_level,
    structlog.stdlib.add_logger_name,
    structlog.stdlib.add_log_level,
    add_correlation_id,
    structlog.processors.TimeStamper(fmt='iso', utc=False),
    structlog.processors.StackInfoRenderer(),
    structlog.processors.format_exc_info,
    structlog.processors.UnicodeDecoder(),
    structlog.stdlib.render_to_log_kwargs,
]

# Active processors — console by default, overridden to JSON in prod by setup_app_logger
_processors = _console_processors

structlog.configure(
    processors=_processors,
    wrapper_class=structlog.stdlib.BoundLogger,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=False,
)


# ── Formatters and handlers ────────────────────────────────────────────────────

_json_formatter      = JsonFormatter('%(timestamp)s %(logger)s %(level)s %(module)s %(lineno)d %(message)s')
_console_handler     = StreamHandler(stream=sys.stdout)
_json_stream_handler = StreamHandler(stream=sys.stdout, formatter=_json_formatter)


# ── Public API ─────────────────────────────────────────────────────────────────

def get_logger(
    name: str,
    level: int = logging.INFO,
    handlers: list[logging.Handler] | None = None,
) -> structlog.stdlib.BoundLogger:
    logger = structlog.get_logger(name)
    logger.setLevel(level)
    logger.handlers.clear()

    for handler in (handlers or [_console_handler]):
        logger.addHandler(handler)

    return logger


_default_app_logger = get_logger(name='app', level=logging.INFO)


def setup_log_rotation(
    loggers: list[structlog.stdlib.BoundLogger | logging.Logger | str],
    filepath: str,
    max_bytes: int = 1024 * 1024 * 10,
    backup_count: int = 5,
    formatter: logging.Formatter | None = None,
) -> None:
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(filepath, maxBytes=max_bytes, backupCount=backup_count)
    if formatter:
        file_handler.setFormatter(formatter)

    for logger in loggers:
        if isinstance(logger, str):
            get_logger(logger).addHandler(file_handler)
        else:
            logger.addHandler(file_handler)


def get_app_logger(suffix: str | None = None) -> structlog.stdlib.BoundLogger:
    if not suffix:
        return _default_app_logger
    return structlog.stdlib.BoundLogger(
        logger=_default_app_logger.getChild(suffix),
        processors=_processors,
        context=structlog.get_context(_default_app_logger),
    )


def setup_app_logger(
    app: FastAPI,
    filepath: str | None = None,
    max_bytes: int = 1024 * 1024 * 10,
    backup_count: int = 5,
) -> None:
    """Configure app logger.

    - Dev (no filepath): pretty colored console output.
    - Prod (filepath set): pretty console + JSON rotating file.
    """
    app.state.logger = _default_app_logger
    app.state.get_child_logger = get_app_logger

    if filepath:
        # Switch structlog to JSON processors for file output
        structlog.configure(processors=_json_processors)
        _default_app_logger.handlers.clear()
        _default_app_logger.addHandler(_json_stream_handler)

        setup_log_rotation(
            loggers=[_default_app_logger],
            filepath=filepath,
            max_bytes=max_bytes,
            backup_count=backup_count,
            formatter=_json_formatter,
        )


# ── Decorators ─────────────────────────────────────────────────────────────────

def log_decorator(  # noqa: ANN201
    logger: structlog.stdlib.BoundLogger = _default_app_logger,
    on_start_msg: str = '',
    on_end_msg: str = '',
    on_error_msg: str = '',
):
    def decorator(func):  # noqa: ANN001, ANN202
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            if on_start_msg:
                logger.info(on_start_msg)
            try:
                result = func(*args, **kwargs)
                if on_end_msg:
                    logger.info(on_end_msg)
            except Exception as e:
                if on_error_msg:
                    logger.exception(on_error_msg, exc_info=e)
                raise
            return result
        return wrapper
    return decorator


def async_log_decorator(  # noqa: ANN201
    logger: structlog.stdlib.BoundLogger = _default_app_logger,
    on_start_msg: str = '',
    on_end_msg: str = '',
    on_error_msg: str = '',
):
    def decorator(func):  # noqa: ANN001, ANN202
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            if on_start_msg:
                logger.info(on_start_msg)
            try:
                result = await func(*args, **kwargs)
                if on_end_msg:
                    logger.info(on_end_msg)
            except Exception as e:
                if on_error_msg:
                    logger.exception(on_error_msg, exc_info=e)
                raise
            return result
        return wrapper
    return decorator
