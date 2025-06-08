"""
Input validation and sanitization utilities for the AI Assistant.
Provides functions to validate and sanitize user input to prevent security vulnerabilities.
"""

import re
import html
from typing import Any, Dict, List, Optional, Union, Callable
import unicodedata

import structlog
from pydantic import BaseModel, Field, validator

# Setup logging
logger = structlog.get_logger(__name__)


class ValidationError(Exception):
    """Exception raised for validation errors."""
    def __init__(self, message: str, field: Optional[str] = None):
        self.message = message
        self.field = field
        super().__init__(self.message)


def sanitize_html(text: str) -> str:
    """
    Sanitize HTML content to prevent XSS attacks.
    
    Args:
        text: The text to sanitize
        
    Returns:
        Sanitized text with HTML entities escaped
    """
    return html.escape(text)


def sanitize_filename(filename: str) -> str:
    """
    Sanitize a filename to prevent path traversal attacks.
    
    Args:
        filename: The filename to sanitize
        
    Returns:
        Sanitized filename
    """
    # Remove any directory traversal attempts
    sanitized = os.path.basename(filename)
    
    # Remove any non-alphanumeric characters except for common filename chars
    sanitized = re.sub(r'[^\w\-\.]', '_', sanitized)
    
    return sanitized


def sanitize_sql(sql_input: str) -> str:
    """
    Sanitize SQL input to prevent SQL injection.
    Note: This is a basic sanitization and should not replace parameterized queries.
    
    Args:
        sql_input: The SQL input to sanitize
        
    Returns:
        Sanitized SQL input
    """
    # Replace single quotes with double single quotes (SQL escape)
    sanitized = sql_input.replace("'", "''")
    
    # Remove SQL comments
    sanitized = re.sub(r'--.*$', '', sanitized, flags=re.MULTILINE)
    sanitized = re.sub(r'/\*.*?\*/', '', sanitized, flags=re.DOTALL)
    
    return sanitized


def normalize_unicode(text: str) -> str:
    """
    Normalize Unicode text to prevent Unicode-based attacks.
    
    Args:
        text: The text to normalize
        
    Returns:
        Normalized text
    """
    return unicodedata.normalize('NFKC', text)


def validate_email(email: str) -> bool:
    """
    Validate an email address.
    
    Args:
        email: The email address to validate
        
    Returns:
        True if valid, False otherwise
    """
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def validate_url(url: str) -> bool:
    """
    Validate a URL.
    
    Args:
        url: The URL to validate
        
    Returns:
        True if valid, False otherwise
    """
    pattern = r'^(https?|ftp)://[^\s/$.?#].[^\s]*$'
    return bool(re.match(pattern, url))


def validate_alphanumeric(text: str) -> bool:
    """
    Validate that text contains only alphanumeric characters.
    
    Args:
        text: The text to validate
        
    Returns:
        True if valid, False otherwise
    """
    return bool(re.match(r'^[a-zA-Z0-9]+$', text))


class InputValidator:
    """
    Input validation utility class.
    Provides methods to validate various types of input.
    """
    
    @staticmethod
    def validate_length(text: str, min_length: int = 0, max_length: Optional[int] = None) -> bool:
        """
        Validate text length.
        
        Args:
            text: The text to validate
            min_length: Minimum allowed length
            max_length: Maximum allowed length (None for no limit)
            
        Returns:
            True if valid, False otherwise
        """
        if len(text) < min_length:
            return False
        
        if max_length is not None and len(text) > max_length:
            return False
        
        return True
    
    @staticmethod
    def validate_range(value: Union[int, float], min_value: Optional[Union[int, float]] = None, 
                      max_value: Optional[Union[int, float]] = None) -> bool:
        """
        Validate that a numeric value is within a specified range.
        
        Args:
            value: The value to validate
            min_value: Minimum allowed value (None for no minimum)
            max_value: Maximum allowed value (None for no maximum)
            
        Returns:
            True if valid, False otherwise
        """
        if min_value is not None and value < min_value:
            return False
        
        if max_value is not None and value > max_value:
            return False
        
        return True
    
    @staticmethod
    def validate_pattern(text: str, pattern: str) -> bool:
        """
        Validate text against a regex pattern.
        
        Args:
            text: The text to validate
            pattern: Regex pattern to match against
            
        Returns:
            True if valid, False otherwise
        """
        return bool(re.match(pattern, text))
    
    @staticmethod
    def validate_enum(value: Any, allowed_values: List[Any]) -> bool:
        """
        Validate that a value is one of the allowed values.
        
        Args:
            value: The value to validate
            allowed_values: List of allowed values
            
        Returns:
            True if valid, False otherwise
        """
        return value in allowed_values


class ValidationMiddleware:
    """
    Middleware for validating and sanitizing request data.
    """
    
    def __init__(self, validators: Dict[str, Callable] = None, sanitizers: Dict[str, Callable] = None):
        """
        Initialize the middleware.
        
        Args:
            validators: Dictionary mapping field names to validator functions
            sanitizers: Dictionary mapping field names to sanitizer functions
        """
        self.validators = validators or {}
        self.sanitizers = sanitizers or {}
        self.logger = logger
    
    def validate_and_sanitize(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and sanitize request data.
        
        Args:
            data: The data to validate and sanitize
            
        Returns:
            Sanitized data
            
        Raises:
            ValidationError: If validation fails
        """
        result = {}
        
        for field, value in data.items():
            # Apply validator if one exists for this field
            if field in self.validators:
                validator_func = self.validators[field]
                if not validator_func(value):
                    self.logger.warning(
                        "Validation failed",
                        field=field,
                        value=value,
                        event_type="validation_failure"
                    )
                    raise ValidationError(f"Validation failed for field: {field}", field)
            
            # Apply sanitizer if one exists for this field
            if field in self.sanitizers:
                sanitizer_func = self.sanitizers[field]
                value = sanitizer_func(value)
            
            result[field] = value
        
        return result


# Import needed for sanitize_filename
import os