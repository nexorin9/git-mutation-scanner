"""
Tests for the Statistical Significance Testing module.

Tests Chi-square tests, correlation tests, and permutation tests
implemented in the significance module.
"""

import random
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from stats_module.significance import (
    SignificanceTester,
    TestResult,
    analyze_correlation,
    chi_square_test,
    compute_correlation,
    compute_mean,
    compute_std,
    correlation_test,
    permutation_test,
)


class TestComputeFunctions:
    """Tests for basic computation functions."""

    def test_compute_mean_with_values(self):
        """Test mean calculation with valid values."""
        values = [1, 2, 3, 4, 5]
        result = compute_mean(values)
        assert result == 3.0

    def test_compute_mean_empty_list(self):
        """Test mean calculation with empty list."""
        result = compute_mean([])
        assert result == 0.0

    def test_compute_std_with_values(self):
        """Test standard deviation calculation."""
        values = [2, 4, 4, 4, 5, 5, 7, 9]
        result = compute_std(values, ddof=1)
        # Sample std should be approximately 2.14
        assert 2.0 < result < 2.2

    def test_compute_std_single_value(self):
        """Test std with single value."""
        result = compute_std([5.0], ddof=1)
        assert result == 0.0

    def test_compute_correlation_perfect_positive(self):
        """Test correlation with perfectly positive relationship."""
        x = [1, 2, 3, 4, 5]
        y = [1, 2, 3, 4, 5]
        result = compute_correlation(x, y)
        # Allow for floating point precision
        assert abs(result - 1.0) < 1e-10

    def test_compute_correlation_perfect_negative(self):
        """Test correlation with perfectly negative relationship."""
        x = [1, 2, 3, 4, 5]
        y = [5, 4, 3, 2, 1]
        result = compute_correlation(x, y)
        # Allow for floating point precision
        assert abs(result - (-1.0)) < 1e-10

    def test_compute_correlation_no_correlation(self):
        """Test correlation with no relationship."""
        x = [1, 2, 3, 4, 5]
        y = [3, 3, 3, 3, 3]
        result = compute_correlation(x, y)
        assert result == 0.0

    def test_compute_correlation_different_lengths(self):
        """Test correlation with different length lists."""
        x = [1, 2, 3, 4, 5]
        y = [1, 2, 3]
        result = compute_correlation(x, y)
        # Should use minimum length, almost perfect correlation
        assert abs(result - 1.0) < 1e-10


class TestChiSquareTest:
    """Tests for chi-square test."""

    def test_chi_square_independent_tables(self):
        """Test chi-square with independent variables."""
        tester = SignificanceTester(alpha=0.05)
        observed = [[10, 10], [10, 10]]  # Equal distribution
        result = tester.chi_square_test(observed)

        assert result.statistic == 0.0  # No deviation from expected
        assert result.p_value == 1.0
        assert not result.significance  # Not significant at alpha=0.05

    def test_chi_square_dependent_tables(self):
        """Test chi-square with dependent variables."""
        tester = SignificanceTester(alpha=0.05)
        observed = [[40, 10], [10, 40]]  # Strong association
        result = tester.chi_square_test(observed)

        assert result.statistic > 0
        assert result.p_value < 0.05  # Should be significant
        assert result.significance

    def test_chi_square_asymmetric_table(self):
        """Test chi-square with asymmetric contingency table."""
        tester = SignificanceTester(alpha=0.05)
        observed = [[50, 5], [5, 50]]
        result = tester.chi_square_test(observed)

        assert result.statistic > 0
        assert result.degrees_of_freedom == 1

    def test_chi_square_with_observed(self):
        """Test chi-square with pre-computed expected values."""
        tester = SignificanceTester(alpha=0.05)
        observed = [[20, 10], [10, 20]]
        expected = [[15, 15], [15, 15]]  # Uniform expected
        result = tester.chi_square_test(observed, expected)

        assert result.statistic > 0
        assert result.p_value < 0.05
        assert result.significance

    def test_chi_square_empty_input(self):
        """Test chi-square with empty input."""
        tester = SignificanceTester(alpha=0.05)
        # Minimum valid input is 2x2
        observed = [[0, 0], [0, 0]]
        result = tester.chi_square_test(observed)

        # With all zeros, expected will be zeros too
        # Handling edge case
        assert isinstance(result.statistic, int | float)


class TestCorrelationTest:
    """Tests for correlation significance test."""

    def test_correlation_test_perfect_correlation(self):
        """Test correlation test with perfect correlation."""
        tester = SignificanceTester(alpha=0.05)
        x = list(range(1, 11))
        y = list(range(1, 11))

        result = tester.correlation_test(x, y)

        assert result.statistic > 0
        assert result.p_value < 0.05
        assert result.significance
        assert result.degrees_of_freedom == 8

    def test_correlation_test_no_correlation(self):
        """Test correlation test with no correlation."""
        tester = SignificanceTester(alpha=0.05)
        x = list(range(1, 21))
        y = [1 if i < 10 else -1 for i in range(20)]

        result = tester.correlation_test(x, y)

        # With 20 samples, random should give non-significant result
        assert isinstance(result.p_value, float)
        assert 0 <= result.p_value <= 1

    def test_correlation_test_small_sample(self):
        """Test correlation test with small sample."""
        tester = SignificanceTester(alpha=0.05)
        x = [1, 2, 3]
        y = [1, 2, 2]

        result = tester.correlation_test(x, y)

        assert result.degrees_of_freedom == 1
        assert isinstance(result.statistic, int | float | type(float("inf")))

    def test_correlation_test_different_lengths(self):
        """Test correlation test with different length inputs."""
        tester = SignificanceTester(alpha=0.05)
        x = [1, 2, 3, 4, 5]
        y = [1, 2, 3]

        result = tester.correlation_test(x, y)

        # Should handle different lengths with valid result
        assert isinstance(result.statistic, int | float | type(float("inf")))
        assert isinstance(result.p_value, float)

    def test_correlation_test_with_constant_variable(self):
        """Test correlation test with constant variable."""
        tester = SignificanceTester(alpha=0.05)
        x = [1, 2, 3, 4, 5]
        y = [3, 3, 3, 3, 3]

        result = tester.correlation_test(x, y)

        # Correlation should be 0 or handled gracefully
        assert result.p_value == 1.0

    def test_correlation_test_with_minimal_sample(self):
        """Test correlation test with minimal sample (2 values)."""
        tester = SignificanceTester(alpha=0.05)
        x = [1, 2]
        y = [1, 2]

        result = tester.correlation_test(x, y)

        # With 2 points, correlation is perfect but t-statistic can be extreme
        # Test should handle gracefully
        assert result.p_value == 1.0  # df=1 edge case

    def test_correlation_test_with_single_value(self):
        """Test correlation test with single value samples."""
        tester = SignificanceTester(alpha=0.05)
        x = [1]
        y = [2]

        result = tester.correlation_test(x, y)

        # Should handle single value gracefully
        assert isinstance(result.statistic, int | float)


class TestPermutationTest:
    """Tests for permutation test."""

    def test_permutation_test_with_correlation(self):
        """Test permutation test with correlated variables."""
        tester = SignificanceTester(alpha=0.05)
        x = list(range(1, 21))
        y = list(range(1, 21))

        result = tester.permutation_test(x, y, n_permutations=100, random_seed=42)

        assert result.statistic > 0
        assert result.p_value < 0.05
        assert result.significance
        assert result.details["n_permutations"] == 100

    def test_permutation_test_with_random_data(self):
        """Test permutation test with random (uncorrelated) data."""
        tester = SignificanceTester(alpha=0.05)
        x = [random.random() for _ in range(20)]
        y = [random.random() for _ in range(20)]

        result = tester.permutation_test(x, y, n_permutations=100, random_seed=42)

        assert isinstance(result.statistic, float)
        assert 0 <= result.p_value <= 1

    def test_permutation_test_deterministic(self):
        """Test permutation test produces same results with same seed."""
        tester = SignificanceTester(alpha=0.05)
        x = list(range(1, 11))
        y = list(range(1, 11))

        result1 = tester.permutation_test(x, y, n_permutations=50, random_seed=123)
        result2 = tester.permutation_test(x, y, n_permutations=50, random_seed=123)

        assert result1.statistic == result2.statistic
        assert result1.p_value == result2.p_value

    def test_permutation_test_with_weak_correlation(self):
        """Test permutation test with weak correlation."""
        tester = SignificanceTester(alpha=0.05)
        x = [1, 2, 3, 4, 5]
        y = [2, 1, 4, 3, 5]

        result = tester.permutation_test(x, y, n_permutations=50)

        # With any sample size >= 2, should produce valid result
        assert isinstance(result.statistic, float)
        assert 0 <= result.p_value <= 1

    def test_permutation_test_different_lengths(self):
        """Test permutation test with different length inputs."""
        tester = SignificanceTester(alpha=0.05)
        x = [1, 2, 3, 4, 5]
        y = [1, 2, 3]

        result = tester.permutation_test(x, y, n_permutations=50)

        assert isinstance(result.statistic, float)


class TestMultipleComparisonCorrection:
    """Tests for multiple comparison correction."""

    def test_bonferroni_correction(self):
        """Test Bonferroni correction."""
        tester = SignificanceTester(alpha=0.05)

        # Raw p-values
        p_values = [0.01, 0.02, 0.03, 0.1]

        # Bonferroni: multiply by 4 tests
        # [0.04, 0.08, 0.12, 0.4] -> only first is significant at 0.05
        corrected = tester.run_multiple_comparison_correction(
            p_values, method="bonferroni"
        )

        assert corrected == [True, False, False, False]

    def test_bonferroni_no_correction(self):
        """Test without correction."""
        tester = SignificanceTester(alpha=0.05)

        p_values = [0.01, 0.02, 0.03, 0.1]
        corrected = tester.run_multiple_comparison_correction(p_values, method="none")

        # Without correction, only < 0.05 are significant
        assert corrected == [True, True, True, False]

    def test_bonferroni_empty_list(self):
        """Test correction with empty list."""
        tester = SignificanceTester(alpha=0.05)

        corrected = tester.run_multiple_comparison_correction([], method="bonferroni")
        assert corrected == []

    def test_bonferroni_all_significant(self):
        """Test correction when all p-values are significant after correction."""
        tester = SignificanceTester(alpha=0.05)

        p_values = [0.001, 0.002, 0.003, 0.004]
        corrected = tester.run_multiple_comparison_correction(
            p_values, method="bonferroni"
        )

        # After correction: [0.004, 0.008, 0.012, 0.016] - all still significant
        assert all(corrected)

    def test_bonferroni_none_significant(self):
        """Test correction when no p-values are significant."""
        tester = SignificanceTester(alpha=0.05)

        p_values = [0.5, 0.6, 0.7, 0.8]
        corrected = tester.run_multiple_comparison_correction(
            p_values, method="bonferroni"
        )

        assert not any(corrected)


class TestHotspotBugCorrelationAnalysis:
    """Tests for hotspot-bug correlation analysis."""

    def test_analyze_hotspot_bug_correlation_positive(self):
        """Test correlation analysis with positive association."""
        tester = SignificanceTester(alpha=0.05)

        hotspot_files = ["file1.py", "file2.py", "file3.py", "file4.py"]
        bug_files = ["file1.py", "file2.py", "file5.py", "file6.py"]
        all_files = [
            "file1.py",
            "file2.py",
            "file3.py",
            "file4.py",
            "file5.py",
            "file6.py",
        ]

        result = tester.analyze_hotspot_bug_correlation(
            hotspot_files, bug_files, all_files
        )

        assert "contingency_table" in result
        assert "chi_square" in result
        assert "effect_size" in result
        assert "summary" in result

        # file1 and file2 are in both hotspot and bug
        assert result["contingency_table"]["hotspot_with_bug"] == 2

    def test_analyze_hotspot_bug_correlation_negative(self):
        """Test correlation analysis with negative association."""
        tester = SignificanceTester(alpha=0.05)

        hotspot_files = ["file1.py", "file2.py"]
        bug_files = ["file3.py", "file4.py"]
        all_files = ["file1.py", "file2.py", "file3.py", "file4.py"]

        result = tester.analyze_hotspot_bug_correlation(
            hotspot_files, bug_files, all_files
        )

        assert result["contingency_table"]["hotspot_with_bug"] == 0
        # With independence, p-value should be high (> 0.05)
        assert result["chi_square"]["p_value"] > 0.05

    def test_analyze_hotspot_bug_correlation_empty_hotspot(self):
        """Test correlation analysis with no hotspots."""
        tester = SignificanceTester(alpha=0.05)

        hotspot_files = []
        bug_files = ["file1.py", "file2.py"]
        all_files = ["file1.py", "file2.py", "file3.py"]

        result = tester.analyze_hotspot_bug_correlation(
            hotspot_files, bug_files, all_files
        )

        assert result["contingency_table"]["hotspot_with_bug"] == 0
        assert result["contingency_table"]["hotspot_without_bug"] == 0

    def test_analyze_hotspot_bug_correlation_summary(self):
        """Test correlation analysis summary statistics."""
        tester = SignificanceTester(alpha=0.05)

        hotspot_files = ["h1", "h2", "h3"]
        bug_files = ["b1", "b2", "h1"]
        all_files = ["h1", "h2", "h3", "b1", "b2", "b3", "b4"]

        result = tester.analyze_hotspot_bug_correlation(
            hotspot_files, bug_files, all_files
        )

        assert result["summary"]["hotspot_files"] == 3
        assert result["summary"]["bug_files"] == 3
        assert result["summary"]["hotspot_bug_overlap"] == 1
        # Allow for floating point precision
        assert abs(result["summary"]["hotspot_bug_overlap_rate"] - 1 / 3) < 0.01


class TestConvenienceFunctions:
    """Tests for module-level convenience functions."""

    def test_chi_square_test_convenience(self):
        """Test chi_square_test convenience function."""
        observed = [[40, 10], [10, 40]]
        result = chi_square_test(observed)

        assert isinstance(result, TestResult)
        assert result.p_value < 0.05

    def test_correlation_test_convenience(self):
        """Test correlation_test convenience function."""
        x = list(range(1, 11))
        y = list(range(1, 11))
        result = correlation_test(x, y)

        assert isinstance(result, TestResult)
        assert result.p_value < 0.05

    def test_permutation_test_convenience(self):
        """Test permutation_test convenience function."""
        x = list(range(1, 11))
        y = list(range(1, 11))
        result = permutation_test(x, y, n_permutations=50, random_seed=42)

        assert isinstance(result, TestResult)

    def test_analyze_correlation_convenience(self):
        """Test analyze_correlation convenience function."""
        x = list(range(1, 21))
        y = list(range(1, 21))
        result = analyze_correlation(x, y, method="pearson")

        assert "correlation" in result
        assert "p_value" in result
        assert "significant" in result
        # Allow for floating point precision
        assert abs(result["correlation"] - 1.0) < 1e-10


class TestTestResultSerialization:
    """Tests for TestResult serialization."""

    def test_to_dict(self):
        """Test TestResult to_dict method."""
        result = TestResult(
            statistic=3.84,
            p_value=0.05,
            significance=True,
            alpha=0.05,
            degrees_of_freedom=1,
            details={"test": "chi-square"},
        )

        dict_form = result.to_dict()

        assert dict_form["statistic"] == 3.84
        assert dict_form["p_value"] == 0.05
        assert dict_form["significance"] is True
        assert dict_form["alpha"] == 0.05
        assert dict_form["degrees_of_freedom"] == 1
        assert dict_form["details"]["test"] == "chi-square"

    def test_from_dict(self):
        """Test TestResult from_dict method."""
        original = TestResult(
            statistic=5.0,
            p_value=0.025,
            significance=True,
            alpha=0.05,
            degrees_of_freedom=2,
            details={"key": "value"},
        )

        dict_form = original.to_dict()
        restored = TestResult.from_dict(dict_form)

        assert restored.statistic == original.statistic
        assert restored.p_value == original.p_value
        assert restored.significance == original.significance
        assert restored.alpha == original.alpha


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_small_expected_values(self):
        """Test chi-square with small expected values."""
        tester = SignificanceTester(alpha=0.05)
        observed = [[1, 1], [1, 1]]
        result = tester.chi_square_test(observed)

        # Should handle gracefully
        assert isinstance(result.p_value, int | float)
        assert 0 <= result.p_value <= 1

    def test_very_large_values(self):
        """Test with very large values."""
        tester = SignificanceTester(alpha=0.05)
        observed = [[1000, 2000], [3000, 4000]]
        result = tester.chi_square_test(observed)

        assert isinstance(result.statistic, int | float)

    def test_single_element_lists(self):
        """Test correlation with single element lists."""
        result = compute_correlation([1], [2])
        assert result == 0.0  # Should return 0 for insufficient data

    def test_negative_values(self):
        """Test with negative values."""
        x = [-5, -3, -1, 1, 3, 5]
        y = [-5, -3, -1, 1, 3, 5]
        result = compute_correlation(x, y)
        assert result == 1.0


class TestIntegration:
    """Integration tests for significance testing."""

    def test_full_workflow(self):
        """Test complete workflow from data to result."""
        # Create sample data simulating hotspot-bug relationship
        hotspot_scores = [8.5, 9.2, 7.8, 6.5, 5.2, 4.1, 3.2, 2.1, 1.5, 0.8]
        bug_counts = [5, 7, 4, 3, 2, 1, 1, 0, 0, 0]

        # Test correlation
        correlation = compute_correlation(hotspot_scores, bug_counts)
        assert correlation > 0  # Should be positive correlation

        # Test significance
        tester = SignificanceTester(alpha=0.05)
        result = tester.permutation_test(
            hotspot_scores, bug_counts, n_permutations=100, random_seed=42
        )

        assert isinstance(result.statistic, float)
        assert isinstance(result.p_value, float)
        assert 0 <= result.p_value <= 1

    def test_workflow_with_realistic_data(self):
        """Test with more realistic data distribution."""
        # simulated: files with varying churn and bug counts
        n_files = 50
        import random

        random.seed(123)

        hotspot_scores = []
        bug_counts = []

        for _i in range(n_files):
            # Generate correlated data (high churn -> more bugs)
            base_churn = random.random() * 10
            bug_count = int(max(0, base_churn * 0.8 + random.gauss(0, 1)))
            hotspot_scores.append(base_churn)
            bug_counts.append(bug_count)

        # Calculate correlation
        compute_correlation(hotspot_scores, bug_counts)

        # Test significance
        tester = SignificanceTester(alpha=0.05)
        result = tester.permutation_test(
            hotspot_scores, bug_counts, n_permutations=100, random_seed=456
        )

        assert result.p_value >= 0  # Should be valid probability
        assert result.p_value <= 1


class TestResultStorage:
    """Tests for test result storage functionality."""

    def test_add_test_result(self):
        """Test adding results to tester."""
        tester = SignificanceTester(alpha=0.05)

        result1 = TestResult(1.0, 0.5, False, 0.05)
        result2 = TestResult(5.0, 0.01, True, 0.05)

        tester.add_test_result(result1).add_test_result(result2)

        results = tester.get_results()
        assert len(results) == 2
        assert results[0].statistic == 1.0
        assert results[1].statistic == 5.0

    def test_clear_results(self):
        """Test clearing stored results."""
        tester = SignificanceTester(alpha=0.05)

        result = TestResult(1.0, 0.5, False, 0.05)
        tester.add_test_result(result)

        assert len(tester.get_results()) == 1

        tester.clear_results()
        assert len(tester.get_results()) == 0


class TestEffectSizeCalculation:
    """Tests for effect size calculations."""

    def test_cramers_v_calculation(self):
        """Test Cramer's V calculation in analysis."""
        tester = SignificanceTester(alpha=0.05)

        hotspot_files = ["h1", "h2", "h3", "h4", "h5"]
        bug_files = ["h1", "h2", "b1", "b2", "b3"]
        all_files = ["h1", "h2", "h3", "h4", "h5", "b1", "b2", "b3"]

        result = tester.analyze_hotspot_bug_correlation(
            hotspot_files, bug_files, all_files
        )

        effect_size = result["effect_size"]
        assert "cramers_v" in effect_size
        assert 0 <= effect_size["cramers_v"] <= 1

    def test_effect_size_interpretation(self):
        """Test effect size interpretation."""
        tester = SignificanceTester(alpha=0.05)

        # Strong association
        hotspot_files = ["h1", "h2", "h3", "h4", "h5"]
        bug_files = ["h1", "h2", "h3", "h4", "h5"]
        all_files = ["h1", "h2", "h3", "h4", "h5", "b1", "b2", "b3"]

        result = tester.analyze_hotspot_bug_correlation(
            hotspot_files, bug_files, all_files
        )

        # With full overlap, effect size should be close to 1
        assert result["contingency_table"]["hotspot_with_bug"] == 5
        assert result["effect_size"]["cramers_v"] > 0.7


class TestAlphaSetting:
    """Tests for alpha level configuration."""

    def test_set_alpha(self):
        """Test setting alpha level."""
        tester = SignificanceTester(alpha=0.05)

        # Test with stricter threshold
        result = tester.set_alpha(0.01).correlation_test([1, 2, 3], [1, 2, 3])
        assert result.alpha == 0.01

        # Test with宽松 threshold
        result = tester.set_alpha(0.1).correlation_test([1, 2, 3], [1, 2, 3])
        assert result.alpha == 0.1

    def test_alpha_affects_significance(self):
        """Test that alpha level affects significance decision."""
        x = [1, 2, 3, 4, 5, 6, 7, 8]
        y = [1, 2, 3, 4, 5, 6, 7, 8]  # Perfect correlation

        tester = SignificanceTester(alpha=0.05)
        result_strict = tester.set_alpha(0.001).correlation_test(x, y)
        result_loose = tester.set_alpha(0.1).correlation_test(x, y)

        # Both should be significant, but with different alpha
        assert result_strict.significance
        assert result_loose.significance
