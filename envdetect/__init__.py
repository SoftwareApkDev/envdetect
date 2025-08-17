"""
This package provides functions for environment detection.
"""

from .detect import (
    python_info,
    os_info,
    cpu_info,
    memory_info,
    gpu_info,
    environment_summary,
)

__all__ = [
    "python_info",
    "os_info",
    "cpu_info",
    "memory_info",
    "gpu_info",
    "environment_summary",
]