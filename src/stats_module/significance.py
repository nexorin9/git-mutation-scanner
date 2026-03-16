"""
Statistical Significance Testing Module for Git Mutation Scanner.

This module provides statistical tests to validate the significance of findings
in mutation analysis, including chi-square tests, correlation tests, and
permutation tests.

Biological Inspiration:
- Chi-square test: Like testing if observed mutation frequencies differ from
  expected Mendelian ratios
- Correlation: Like studying if mutation rates correlate with environmental factors
- Permutation test: Like randomlyreshuffling genetic sequences to establish baseline
"""

import math
import random
from dataclasses import dataclass
from typing import Any, Optional

# Try to import scipy, fall back to manual implementation if not available
try:
    import scipy.stats as scipy_stats

    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    scipy_stats = None


@dataclass
class TestResult:
    """
    Represents the result of a statistical test.

    Attributes:
        statistic: The test statistic value
        p_value: The computed p-value
        significance: Whether the result is significant at alpha level
        alpha: The significance level used
        degrees_of_freedom: Degrees of freedom (for tests that use it)
        details: Additional test-specific details
    """

    statistic: float
    p_value: float
    significance: bool
    alpha: float
    degrees_of_freedom: Optional[int] = None
    details: dict[str, Any] = None  # type: ignore

    def to_dict(self) -> dict[str, Any]:
        """Convert test result to dictionary for serialization."""
        return {
            "statistic": self.statistic,
            "p_value": self.p_value,
            "significance": self.significance,
            "alpha": self.alpha,
            "degrees_of_freedom": self.degrees_of_freedom,
            "details": self.details or {},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TestResult":
        """Create TestResult from dictionary."""
        return cls(
            statistic=data["statistic"],
            p_value=data["p_value"],
            significance=data["significance"],
            alpha=data["alpha"],
            degrees_of_freedom=data.get("degrees_of_freedom"),
            details=data.get("details", {}),
        )


def compute_mean(values: list[float]) -> float:
    """
    Compute the arithmetic mean of a list of values.

    Args:
        values: List of numeric values

    Returns:
        The mean of the values
    """
    if not values:
        return 0.0
    return sum(values) / len(values)


def compute_std(values: list[float], ddof: int = 0) -> float:
    """
    Compute the standard deviation of a list of values.

    Args:
        values: List of numeric values
        ddof: Delta degrees of freedom (0 for population std, 1 for sample std)

    Returns:
        The standard deviation of the values
    """
    if not values or len(values) <= ddof:
        return 0.0

    mean = compute_mean(values)
    variance = sum((x - mean) ** 2 for x in values) / (len(values) - ddof)
    return math.sqrt(variance)


def compute_correlation(x: list[float], y: list[float]) -> float:
    """
    Compute Pearson correlation coefficient between two lists.

    Args:
        x: First list of numeric values
        y: Second list of numeric values

    Returns:
        Correlation coefficient (-1 to 1)
    """
    n = min(len(x), len(y))
    if n < 2:
        return 0.0

    x = x[:n]
    y = y[:n]

    mean_x = compute_mean(x)
    mean_y = compute_mean(y)

    numerator = sum((x[i] - mean_x) * (y[i] - mean_y) for i in range(n))
    denominator_x = math.sqrt(sum((xi - mean_x) ** 2 for xi in x))
    denominator_y = math.sqrt(sum((yi - mean_y) ** 2 for yi in y))

    if denominator_x * denominator_y == 0:
        return 0.0

    return numerator / (denominator_x * denominator_y)


def calculate_entropy(values: list[float]) -> float:
    """
    Calculate Shannon entropy from a list of values (treated as probability distribution).

    Args:
        values: List of non-negative values that sum to a positive number

    Returns:
        Shannon entropy (bits)
    """
    total = sum(values)
    if total == 0:
        return 0.0

    # Normalize to probability distribution
    probs = [v / total for v in values if v > 0]

    if not probs:
        return 0.0

    entropy = 0.0
    for p in probs:
        if p > 0:
            entropy -= p * math.log2(p)

    return entropy


class SignificanceTester:
    """
    Statistical significance tester for mutation analysis.

    Provides methods to test:
    - Chi-square tests for categorical data (hotspot-bug association)
    - Correlation tests for continuous variables (entropy vs bug count)
    - Permutation tests for robust p-value estimation
    - Multiple comparison correction (Bonferroni)
    """

    def __init__(self, alpha: float = 0.05):
        """
        Initialize the significance tester.

        Args:
            alpha: Significance level (default 0.05)
        """
        self.alpha = alpha
        self._results: list[TestResult] = []

    def set_alpha(self, alpha: float) -> "SignificanceTester":
        """
        Set the significance level.

        Args:
            alpha: New significance level

        Returns:
            Self for method chaining
        """
        self.alpha = alpha
        return self

    def chi_square_test(
        self,
        observed: list[list[int]],
        expected: Optional[list[list[float]]] = None,
    ) -> TestResult:
        """
        Perform chi-square test for independence.

        Used to test if hotspot classification is independent of bug occurrence.

        Args:
            observed: 2D list of observed counts [[A, B], [C, D]]
            expected: Optional 2D list of expected counts (if None,计算期望)

        Returns:
            TestResult with chi-square statistic and p-value
        """
        if SCIPY_AVAILABLE and scipy_stats is not None:
            try:
                chi2, p, dof, expected_arr = scipy_stats.chi2_contingency(observed)
                return TestResult(
                    statistic=chi2,
                    p_value=p,
                    significance=p < self.alpha,
                    alpha=self.alpha,
                    degrees_of_freedom=dof,
                    details={
                        "observed": observed,
                        "expected": expected_arr.tolist()
                        if expected_arr is not None
                        else [],
                        "test_type": "chi-square_contingency",
                    },
                )
            except (ValueError, RuntimeError):
                pass

        # Manual chi-square calculation
        return self._chi_square_manual(observed, expected)

    def _chi_square_manual(
        self,
        observed: list[list[int]],
        expected: Optional[list[list[float]]] = None,
    ) -> TestResult:
        """
        Manual chi-square calculation without scipy.

        Args:
            observed: 2D list of observed counts
            expected: Optional 2D list of expected counts

        Returns:
            TestResult
        """
        # Flatten observed for calculation
        observed_flat = [item for row in observed for item in row]
        total = sum(observed_flat)

        if expected is None:
            # Calculate expected values based on marginal totals
            row_totals = [sum(row) for row in observed]
            col_totals = [
                sum(observed[i][j] for i in range(len(observed)))
                for j in range(len(observed[0]))
            ]

            expected = []
            for i in range(len(observed)):
                row = []
                for j in range(len(observed[0])):
                    expected_val = (
                        (row_totals[i] * col_totals[j]) / total if total > 0 else 0
                    )
                    row.append(expected_val)
                expected.append(row)

        # Calculate chi-square statistic
        chi2 = 0.0
        for i in range(len(observed)):
            for j in range(len(observed[0])):
                observed_val = observed[i][j]
                expected_val = expected[i][j]
                if expected_val > 0:
                    chi2 += ((observed_val - expected_val) ** 2) / expected_val

        # Degrees of freedom
        dof = (len(observed) - 1) * (len(observed[0]) - 1)

        # Calculate p-value using chi-square CDF
        p_value = self._chi_square_p_value(chi2, dof)

        return TestResult(
            statistic=chi2,
            p_value=p_value,
            significance=p_value < self.alpha,
            alpha=self.alpha,
            degrees_of_freedom=dof,
            details={
                "observed": observed,
                "expected": expected,
                "test_type": "manual_chi_square",
            },
        )

    def _chi_square_p_value(self, chi2: float, dof: int) -> float:
        """
        Calculate p-value from chi-square distribution.

        Uses approximation based on gamma function.

        Args:
            chi2: Chi-square statistic
            dof: Degrees of freedom

        Returns:
            P-value (probability of observing this chi2 or higher under null)
        """
        if chi2 <= 0:
            return 1.0
        if dof <= 0:
            return 1.0

        # Using incomplete gamma function approximation
        # p = gamma_cdf(dof/2, chi2/2)
        x = chi2 / 2
        k = dof / 2

        # Incomplete gamma function approximation
        if x < 0:
            return 1.0

        # Regularized incomplete gamma function Q(k, x)
        # p-value = Q(k, x) = 1 - P(k, x)
        return self._regularized_gamma_q(k, x)

    def _regularized_gamma_q(self, k: float, x: float) -> float:
        """
        Calculate regularized incomplete gamma function Q(k, x).

        Q(k, x) = 1 - P(k, x) where P is the lower regularized incomplete gamma.

        Args:
            k: Shape parameter
            x: Value to evaluate at

        Returns:
            Q(k, x)
        """
        if x < 0:
            return 1.0

        # For small x, use series expansion
        if x < k + 1:
            return 1 - self._regularized_gamma_p(k, x)

        # For large x, use continued fraction
        return self._continued_fraction(k, x)

    def _regularized_gamma_p(self, k: float, x: float) -> float:
        """
        Calculate lower regularized incomplete gamma function P(k, x).

        Uses series expansion.

        Args:
            k: Shape parameter
            x: Value to evaluate at

        Returns:
            P(k, x)
        """
        if x < 0:
            return 0.0

        # Series expansion: P(k, x) = x^k * exp(-x) / Gamma(k) * sum(x^n / (k+n)!)
        # Simplified using continued fraction approach

        # Use approximation based on error function for large k
        if k > 50:
            # Approximation using normal distribution
            z = (x - k) / math.sqrt(2 * k)
            return 0.5 * (1 + self._erf(z))

        # Simple approximation
        result = 0.0
        term = 1.0
        for n in range(100):  # Sufficient iterations
            result += term
            term *= x / (k + n)
            if abs(term) < 1e-10:
                break

        # Normalize
        try:
            gamma_k = self._gamma_function(k)
            result *= (x**k) * math.exp(-x) / gamma_k
        except (OverflowError, ValueError):
            pass

        return min(1.0, max(0.0, result))

    def _gamma_function(self, x: float) -> float:
        """
        ApproximateGamma function using Lanczos approximation.

        Args:
            x: Input value

        Returns:
            Gamma(x)
        """
        if x <= 0:
            return float("inf")

        # Lanczos approximation coefficients
        g = 7
        coefficients: list[float] = [
            0.99999999999980993,
            676.5203681218851,
            -1259.1392167224028,
            771.32342877765313,
            -176.61502916214059,
            12.507343278686905,
            -0.13857109526572012,
            9.9843695780195716e-6,
            1.5056327351493116e-7,
        ]

        if x < 0.5:
            return math.pi / (math.sin(math.pi * x) * self._gamma_function(1 - x))

        x -= 1
        a: float = coefficients[0]
        for i in range(1, g + 2):
            a += coefficients[i] / (x + i)

        result: float = (
            math.sqrt(2 * math.pi)
            * (x + g + 0.5) ** (x + 0.5)
            * math.exp(-(x + g + 0.5))
            * a
        )
        return result

    def _erf(self, x: float) -> float:
        """
        Error function approximation.

        Args:
            x: Input value

        Returns:
            erf(x)
        """
        # Constants
        a1 = 0.254829592
        a2 = -0.284496736
        a3 = 1.421413741
        a4 = -1.453152027
        a5 = 1.061405429
        p = 0.3275911

        sign = 1 if x >= 0 else -1
        x = abs(x)

        t = 1.0 / (1.0 + p * x)
        y = 1.0 - (((((a5 * t + a4) * t) + a3) * t + a2) * t + a1) * t * math.exp(
            -x * x
        )

        return sign * y

    def _continued_fraction(self, k: float, x: float) -> float:
        """
        Calculate continued fraction for incomplete gamma function.

        Args:
            k: Shape parameter
            x: Value

        Returns:
            Continued fraction value
        """
        if x <= 0:
            return 1.0

        b = x + 1 - k
        c = 1.0 / 1e-30
        d = 1.0 / b
        h = d

        for i in range(1, 100):
            a = -i * (i - k)
            b += 2.0
            d = a * d + b
            if abs(d) < 1e-30:
                d = 1e-30
            c = b + a / c
            if abs(c) < 1e-30:
                c = 1e-30
            d = 1.0 / d
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < 1e-10:
                break

        return math.exp(-x + k * math.log(x) - self._log_gamma(k)) * h

    def _log_gamma(self, x: float) -> float:
        """
        Log-gamma function using Lanczos approximation.

        Args:
            x: Input value

        Returns:
            ln(Gamma(x))
        """
        # Simple Stirling's approximation for large x
        if x > 20:
            return (x - 0.5) * math.log(x) - x + 0.5 * math.log(2 * math.pi)

        gamma_val = self._gamma_function(x)
        if gamma_val <= 0:
            return float("-inf")
        return math.log(gamma_val)

    def correlation_test(
        self,
        x: list[float],
        y: list[float],
        test_type: str = "pearson",
    ) -> TestResult:
        """
        Test correlation significance between two variables.

        Args:
            x: First variable values
            y: Second variable values
            test_type: "pearson" or "spearman" (currently only Pearson implemented)

        Returns:
            TestResult with correlation coefficient and p-value
        """
        n = min(len(x), len(y))
        if n < 3:
            return TestResult(
                statistic=0.0,
                p_value=1.0,
                significance=False,
                alpha=self.alpha,
                degrees_of_freedom=None,
                details={"message": "Sample size too small", "n": n},
            )

        # Calculate Pearson correlation
        r = compute_correlation(x, y)

        # Convert r to t-statistic
        # t = r * sqrt((n-2) / (1 - r^2))
        if abs(r) >= 1.0:
            return TestResult(
                statistic=float("inf") if r > 0 else float("-inf"),
                p_value=0.0,
                significance=True,
                alpha=self.alpha,
                degrees_of_freedom=n - 2,
                details={"correlation": r, "n": n},
            )

        t_stat = r * math.sqrt((n - 2) / (1 - r * r))

        # Calculate p-value using t-distribution approximation
        p_value = self._t_distribution_p_value(t_stat, n - 2)

        return TestResult(
            statistic=t_stat,
            p_value=p_value,
            significance=p_value < self.alpha,
            alpha=self.alpha,
            degrees_of_freedom=n - 2,
            details={
                "correlation": r,
                "n": n,
                "test_type": "pearson",
            },
        )

    def _t_distribution_p_value(self, t: float, dof: int) -> float:
        """
        Calculate p-value from t-distribution.

        Args:
            t: t-statistic
            dof: Degrees of freedom

        Returns:
            Two-tailed p-value
        """
        if dof <= 0:
            return 1.0

        # Use beta distribution approximation
        # p-value = I_{x}(v/2, 1/2) where x = v/(v + t^2)
        x = dof / (dof + t * t)
        p = self._incomplete_beta(x, dof / 2, 0.5)

        return min(1.0, p)  # Two-tailed

    def _incomplete_beta(self, x: float, a: float, b: float) -> float:
        """
        Calculate incomplete beta function.

        Args:
            x: Value in [0, 1]
            a: First shape parameter
            b: Second shape parameter

        Returns:
            I_x(a, b)
        """
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0

        # Use continued fraction expansion
        if x < (a + 1) / (a + b + 2):
            return self._incomplete_beta_cf(x, a, b)
        else:
            return 1 - self._incomplete_beta_cf(1 - x, b, a)

    def _incomplete_beta_cf(self, x: float, a: float, b: float) -> float:
        """
        Incomplete beta via continued fraction.

        Args:
            x: Value
            a: First shape
            b: Second shape

        Returns:
            I_x(a, b)
        """
        EPS = 1e-10
        MAX_ITER = 100

        # Modified continued fraction for regularized incomplete beta
        am = 1.0
        bm = 1.0
        az = 1.0
        qab = a + b
        qap = a + 1.0
        qam = a - 1.0
        bz = 1.0 - qab * x / qap

        if abs(bz) < EPS:
            bz = EPS

        em = 0.0
        d = 0.0
        ap = 0.0
        bp = 0.0
        old_az = 0.0

        for m in range(MAX_ITER + 1):
            em = float(m)
            em + 1.0

            # Even step
            if em == 0:
                az = 1.0

            aq = em * (b - em) * x / ((qam + em) * (a + em))
            ap = az + aq * am
            bp = bz + aq * bm

            if abs(bp) < EPS:
                bp = EPS

            az = bp
            am = ap
            bm = bp

            # Odd step
            aq = (a + em) * (qab + em) * x / ((a + em) * (qap + em))
            ap = az + aq * am
            bp = bz + aq * bm

            if abs(bp) < EPS:
                bp = EPS

            d = ap / bp
            bz = 1.0 / d
            if abs(bz) < EPS:
                bz = EPS

            az = bp
            am = ap
            bm = bp

            if abs(az - old_az) < EPS * abs(az):
                break

            old_az = az

        # Normalize using beta function
        try:
            ln_beta = self._log_gamma(a) + self._log_gamma(b) - self._log_gamma(a + b)
            result = math.exp(a * math.log(x) + b * math.log(1 - x) - ln_beta) / a
            return result * d
        except (OverflowError, ValueError):
            return 0.5

    def permutation_test(
        self,
        x: list[float],
        y: list[float],
        n_permutations: int = 1000,
        random_seed: Optional[int] = None,
    ) -> TestResult:
        """
        Perform permutation test for correlation significance.

        Randomly reshuffles one variable to establish null distribution.

        Args:
            x: First variable values
            y: Second variable values
            n_permutations: Number of permutations
            random_seed: Random seed for reproducibility

        Returns:
            TestResult with original statistic and permutation p-value
        """
        if random_seed is not None:
            random.seed(random_seed)

        n = min(len(x), len(y))
        if n < 2:
            return TestResult(
                statistic=0.0,
                p_value=1.0,
                significance=False,
                alpha=self.alpha,
                degrees_of_freedom=None,
                details={"message": "Sample size too small", "n": n},
            )

        # Calculate observed correlation
        observed_correlation = compute_correlation(x, y)

        # Generate null distribution
        null_distribution = []
        y_list = list(y)

        for _ in range(n_permutations):
            # Shuffle y values
            shuffled_y = y_list.copy()
            random.shuffle(shuffled_y)

            # Calculate correlation with shuffled y
            perm_correlation = compute_correlation(x, shuffled_y)
            null_distribution.append(perm_correlation)

        # Calculate p-value (two-tailed)
        # Count extreme values (in absolute terms)
        extreme_count = sum(
            1 for r in null_distribution if abs(r) >= abs(observed_correlation)
        )
        p_value = (extreme_count + 1) / (n_permutations + 1)

        return TestResult(
            statistic=observed_correlation,
            p_value=p_value,
            significance=p_value < self.alpha,
            alpha=self.alpha,
            degrees_of_freedom=n - 2,
            details={
                "n_permutations": n_permutations,
                "null_mean": compute_mean(null_distribution),
                "null_std": compute_std(null_distribution, ddof=1),
                "test_type": "permutation",
            },
        )

    def run_multiple_comparison_correction(
        self,
        p_values: list[float],
        method: str = "bonferroni",
    ) -> list[bool]:
        """
        Apply multiple comparison correction to p-values.

        Args:
            p_values: List of raw p-values
            method: "bonferroni" or "none"

        Returns:
            List of booleans indicating significance after correction
        """
        n = len(p_values)
        if n == 0:
            return []

        corrected_significant = []

        for p in p_values:
            if method == "bonferroni":
                # Bonferroni correction: multiply by number of tests
                corrected_p = min(p * n, 1.0)
                corrected_significant.append(corrected_p < self.alpha)
            else:
                # No correction
                corrected_significant.append(p < self.alpha)

        return corrected_significant

    def test_correlation_significance(
        self,
        x: list[float],
        y: list[float],
        method: str = "permutation",
    ) -> TestResult:
        """
        Test if correlation between two variables is significant.

        Convenience method that selects test based on method parameter.

        Args:
            x: First variable
            y: Second variable
            method: "pearson", "permutation", or "chi-square"

        Returns:
            TestResult
        """
        if method == "pearson":
            return self.correlation_test(x, y, test_type="pearson")
        elif method == "permutation":
            return self.permutation_test(x, y)
        else:
            raise ValueError(f"Unknown method: {method}")

    def analyze_hotspot_bug_correlation(
        self,
        hotspot_files: list[str],
        bug_files: list[str],
        all_files: list[str],
    ) -> dict[str, Any]:
        """
        Comprehensive analysis of hotspot-bug correlation.

        Performs multiple statistical tests and combines results.

        Args:
            hotspot_files: List of files identified as hotspots
            bug_files: List of files with bugs
            all_files: List of all files analyzed

        Returns:
            Dict with test results and summary
        """
        # Create contingency table
        hotspot_set = set(hotspot_files)
        bug_set = set(bug_files)
        all_set = set(all_files)

        # Counts
        hot_with_bug = len(hotspot_set & bug_set)
        hot_without_bug = len(hotspot_set - bug_set)
        not_hot_with_bug = len(bug_set - hotspot_set)
        not_hot_without_bug = len(all_set - hotspot_set - bug_set)

        observed = [
            [hot_with_bug, hot_without_bug],
            [not_hot_with_bug, not_hot_without_bug],
        ]

        # Run chi-square test
        chi_result = self.chi_square_test(observed)

        # Calculate effect size (Cramer's V)
        total = sum(sum(row) for row in observed)
        min_dim = min(len(observed) - 1, len(observed[0]) - 1)
        if total > 0 and min_dim > 0:
            cramers_v = math.sqrt(chi_result.statistic / (total * min_dim))
        else:
            cramers_v = 0.0

        # Convert to correlation coefficient approximation
        correlation_approx = cramers_v * math.sqrt(2)

        results = {
            "contingency_table": {
                "hotspot_with_bug": hot_with_bug,
                "hotspot_without_bug": hot_without_bug,
                "not_hotspot_with_bug": not_hot_with_bug,
                "not_hotspot_without_bug": not_hot_without_bug,
            },
            "chi_square": chi_result.to_dict(),
            "effect_size": {
                "cramers_v": round(cramers_v, 4),
                "ph coefficient_approx": round(correlation_approx, 4),
            },
            "summary": {
                "total_files": len(all_set),
                "hotspot_files": len(hotspot_set),
                "bug_files": len(bug_set),
                "hotspot_bug_overlap": hot_with_bug,
                "hotspot_bug_overlap_rate": round(
                    hot_with_bug / max(len(hotspot_set), 1), 4
                ),
            },
        }

        return results

    def add_test_result(self, result: TestResult) -> "SignificanceTester":
        """
        Add a test result to internal list.

        Args:
            result: TestResult to add

        Returns:
            Self for method chaining
        """
        self._results.append(result)
        return self

    def get_results(self) -> list[TestResult]:
        """Get all stored test results."""
        return self._results.copy()

    def clear_results(self) -> "SignificanceTester":
        """Clear all stored test results."""
        self._results.clear()
        return self


# Convenience functions
def chi_square_test(
    observed: list[list[int]],
    expected: Optional[list[list[float]]] = None,
    alpha: float = 0.05,
) -> TestResult:
    """Convenience function for chi-square test."""
    tester = SignificanceTester(alpha=alpha)
    return tester.chi_square_test(observed, expected)


def correlation_test(
    x: list[float],
    y: list[float],
    alpha: float = 0.05,
) -> TestResult:
    """Convenience function for correlation test."""
    tester = SignificanceTester(alpha=alpha)
    return tester.correlation_test(x, y)


def permutation_test(
    x: list[float],
    y: list[float],
    n_permutations: int = 1000,
    alpha: float = 0.05,
    random_seed: Optional[int] = None,
) -> TestResult:
    """Convenience function for permutation test."""
    tester = SignificanceTester(alpha=alpha)
    return tester.permutation_test(x, y, n_permutations, random_seed)


def analyze_correlation(
    x: list[float],
    y: list[float],
    method: str = "permutation",
    alpha: float = 0.05,
) -> dict[str, Any]:
    """
    Comprehensive correlation analysis.

    Args:
        x: First variable
        y: Second variable
        method: Test method ("pearson", "permutation")
        alpha: Significance level

    Returns:
        Dict with correlation coefficient and test results
    """
    r = compute_correlation(x, y)
    tester = SignificanceTester(alpha=alpha)

    if method == "pearson":
        result = tester.correlation_test(x, y)
    else:
        result = tester.permutation_test(x, y)

    return {
        "correlation": round(r, 4),
        "statistic": round(result.statistic, 4),
        "p_value": round(result.p_value, 4),
        "significant": result.significance,
        "alpha": result.alpha,
        "test_result": result.to_dict(),
    }


def beta_distribution_cdf(x: float, a: float, b: float) -> float:
    """
    Calculate CDF of beta distribution.

    Args:
        x: Value in [0, 1]
        a: First shape parameter
        b: Second shape parameter

    Returns:
        CDF value
    """
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0

    # Use regularized incomplete beta function
    tester = SignificanceTester()

    # Access the internal method via a simple approximation
    # For practical purposes, use the continued fraction approach
    if x < (a + 1) / (a + b + 2):
        return tester._incomplete_beta(x, a, b)
    else:
        return 1 - tester._incomplete_beta(1 - x, b, a)
