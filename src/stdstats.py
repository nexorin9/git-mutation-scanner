"""
Standard statistics module wrapper.

This module wraps Python's standard library statistics module to avoid
conflicts with the project's local 'statistics' directory.
"""

from statistics import mean, stdev

__all__ = ["mean", "stdev"]
