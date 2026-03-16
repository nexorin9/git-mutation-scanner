"""
Statistics module for Git Mutation Scanner.

Provides statistical tests and significance analysis for mutation analysis results.
"""

from .significance import (
    SignificanceTester,
    compute_correlation,
    compute_mean,
    compute_std,
)

__all__ = ["SignificanceTester", "compute_correlation", "compute_mean", "compute_std"]
