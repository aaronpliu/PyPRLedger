import logging
import logging.config
from pathlib import Path

import yaml


class TraceContextFilter(logging.Filter):
    """Attach the current OpenTelemetry trace ids to every log record.

    The formatters read ``%(trace_id)s`` and ``%(span_id)s`` unconditionally -
    they are ``-`` when the SDK is absent or the record is outside a span - so
    a slow request in the logs can be followed straight into Jaeger when
    tracing is on, while the same config works when it is off.
    """

    def __init__(self) -> None:
        super().__init__()
        try:
            from opentelemetry import trace as otel_trace

            self._trace = otel_trace
        except ImportError:
            self._trace = None

    def filter(self, record: logging.LogRecord) -> bool:
        trace_id = span_id = "-"
        if self._trace is not None:
            context = self._trace.get_current_span().get_span_context()
            if context.is_valid:
                trace_id = format(context.trace_id, "032x")
                span_id = format(context.span_id, "016x")
        record.trace_id = trace_id
        record.span_id = span_id
        return True


def setup_logging(config_path: str | None = None, env_file: str | None = None) -> None:
    """
    Setup logging configuration from YAML file.

    Args:
        config_path: Path to the logging YAML configuration file.
                    If None, defaults to src/conf/logging.yaml
        env_file: Path to .env file for loading environment variables.
                 If None, tries to load from project root

    Example:
        >>> setup_logging()
        >>> logger = get_logger(__name__)
    """
    # Load environment variables if .env file exists
    if env_file is None:
        # Try to find .env file in project root
        project_root = Path(__file__).parent.parent.parent
        env_paths = [
            project_root / ".env",
            project_root / ".env.local",
        ]

        for env_path in env_paths:
            if env_path.exists():
                try:
                    from dotenv import load_dotenv

                    load_dotenv(env_path)
                    break
                except ImportError:
                    # python-dotenv not installed, skip
                    pass

    # Determine config path
    if config_path is None:
        config_path = Path(__file__).parent.parent / "conf" / "logging.yaml"
    else:
        config_path = Path(config_path)

    # Ensure config file exists
    if not config_path.exists():
        raise FileNotFoundError(f"Logging configuration file not found: {config_path}")

    # Ensure logs directory exists
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # Load logging configuration
    with Path.open(config_path) as f:
        config = yaml.safe_load(f)

    # Apply configuration
    logging.config.dictConfig(config)


# A setting whose name says it holds a credential is written to the audit log
# masked. The log is copied, shipped and read far more widely than the database
# the value belongs to, and a saved key has to stay readable only in the store.
SECRET_SETTING_MARKERS: tuple[str, ...] = (
    "api_key",
    "secret",
    "password",
    "token",
    "credential",
)

REDACTED = "*****"


def redact_setting_value(setting_key: str, value: str) -> str:
    """``value`` as it may be logged: masked when ``setting_key`` names a credential.

    An empty value stays empty, so a cleared setting reads as cleared rather
    than as one that was set to a hidden value.
    """
    if not value:
        return value
    if any(marker in setting_key.lower() for marker in SECRET_SETTING_MARKERS):
        return REDACTED
    return value


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with the specified name.

    Args:
        name: Logger name (typically __name__ of the module)

    Returns:
        Configured logger instance

    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("Application started")
    """
    return logging.getLogger(name)


def get_configured_logger() -> bool:
    """
    Check if logging has been properly configured.

    Returns:
        True if logging is configured, False otherwise
    """
    root_logger = logging.getLogger()
    return len(root_logger.handlers) > 0
