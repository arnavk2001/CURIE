"""
Structured logging module for CURIE Triangle Mesh System.
Provides consistent logging across all services with session_id correlation.
"""

import logging
import json
from datetime import datetime
from typing import Optional, Any
from contextlib import contextmanager


class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured JSON logging with session context."""

    def __init__(self):
        super().__init__()
        self.session_id = None
        self.entity_type = None

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured JSON."""
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Add session and entity context if available
        if self.session_id:
            log_entry["session_id"] = self.session_id
        if self.entity_type:
            log_entry["entity_type"] = self.entity_type

        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        # Add extra fields from record if present
        if hasattr(record, "extra_fields"):
            log_entry.update(record.extra_fields)

        return json.dumps(log_entry)


class StructuredLogger:
    """Wrapper for structured logging with session and entity context."""

    _formatter: Optional[StructuredFormatter] = None
    _session_id: Optional[str] = None
    _entity_type: Optional[str] = None

    @classmethod
    def setup(
        cls,
        entity_type: str,
        session_id: Optional[str] = None,
        log_level: str = "INFO"
    ) -> None:
        """
        Setup structured logging.
        
        Args:
            entity_type: Type of entity (robot, cloud, user, player)
            session_id: Optional session identifier for correlation
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        """
        cls._entity_type = entity_type
        cls._session_id = session_id

        # Create formatter
        cls._formatter = StructuredFormatter()
        cls._formatter.entity_type = entity_type
        cls._formatter.session_id = session_id

        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, log_level))

        # Remove existing handlers
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)

        # Add console handler with structured formatter
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(cls._formatter)
        root_logger.addHandler(console_handler)

    @classmethod
    def get_logger(cls, name: str) -> logging.Logger:
        """Get a logger instance."""
        return logging.getLogger(name)

    @classmethod
    def set_session_context(cls, session_id: Optional[str]) -> None:
        """Update session context for correlation."""
        cls._session_id = session_id
        if cls._formatter:
            cls._formatter.session_id = session_id

    @classmethod
    def set_entity_context(cls, entity_type: str) -> None:
        """Update entity type context."""
        cls._entity_type = entity_type
        if cls._formatter:
            cls._formatter.entity_type = entity_type


def get_logger(name: str) -> logging.Logger:
    """Convenience function to get a logger."""
    return StructuredLogger.get_logger(name)


def log_with_context(
    logger: logging.Logger,
    level: str,
    message: str,
    **extra_fields
) -> None:
    """
    Log a message with additional context fields.
    
    Args:
        logger: Logger instance
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        message: Log message
        **extra_fields: Additional fields to include in log entry
    """
    record = logging.LogRecord(
        name=logger.name,
        level=getattr(logging, level),
        pathname="",
        lineno=0,
        msg=message,
        args=(),
        exc_info=None
    )
    record.extra_fields = extra_fields
    logger.handle(record)


@contextmanager
def temp_session_context(session_id: str):
    """Context manager to temporarily set session context."""
    old_session_id = StructuredLogger._session_id
    StructuredLogger.set_session_context(session_id)
    try:
        yield
    finally:
        StructuredLogger.set_session_context(old_session_id)
