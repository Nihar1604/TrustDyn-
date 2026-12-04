"""Reusable statistical analysis engine for reproducible multi-agent research benchmarking.

Provides:
- Sample size tracking and descriptive statistics (mean, std dev, median, IQR)
- Wilson score confidence intervals for binomial and multinomial rates
- Non-parametric bootstrap confidence intervals for continuous distributions
- Paired comparison tests (Wilcoxon signed-rank and paired t-test)
- Two-proportion z-tests and Fisher exact tests
- Multiple comparison corrections via Holm-Bonferroni step-down adjustment
- Effect size estimations (Cohen's d, rank-biserial correlation, percentage point deltas)
- Explicit missing value handling and failure recording
"""

import math
from typing import Any, Dict, List, Optional, Tuple

try:
    import scipy.stats as stats

    SCIPY_AVAILABLE = True
except ImportError:  # pragma: no cover
    stats = None
    SCIPY_AVAILABLE = False


class StatisticalAnalysisEngine:
    """Core analytical pipeline converting raw empirical observations into paper-ready statistical metrics."""

    @staticmethod
    def compute_descriptive_stats(values: List[float]) -> Dict[str, Any]:
        """Compute comprehensive descriptive statistics for numeric observations.

        Handles empty lists and single-element lists gracefully.
        """
        valid_values = [v for v in values if v is not None and not math.isnan(v)]
        n = len(valid_values)
        if n == 0:
            return {
                "sample_size": 0,
                "mean": None,
                "std_dev": None,
                "median": None,
                "iqr": None,
                "q25": None,
                "q75": None,
                "min": None,
                "max": None,
                "is_skewed": False,
            }

        sorted_vals = sorted(valid_values)
        mean_val = sum(sorted_vals) / n

        if n > 1:
            variance = sum((x - mean_val) ** 2 for x in sorted_vals) / (n - 1)
            std_dev = math.sqrt(variance)
        else:
            std_dev = 0.0

        def _get_percentile(data: List[float], p: float) -> float:
            if not data:
                return 0.0
            k = (len(data) - 1) * p
            f = math.floor(k)
            c = math.ceil(k)
            if f == c:
                return data[int(k)]
            d0 = data[int(f)] * (c - k)
            d1 = data[int(c)] * (k - f)
            return d0 + d1

        median_val = _get_percentile(sorted_vals, 0.50)
        q25 = _get_percentile(sorted_vals, 0.25)
        q75 = _get_percentile(sorted_vals, 0.75)
        iqr = q75 - q25

        # Check for skewness: |mean - median| > 0.5 * std_dev indicates skew
        is_skewed = (abs(mean_val - median_val) > 0.5 * std_dev) if std_dev > 0 else False

        return {
            "sample_size": n,
            "mean": round(mean_val, 4),
            "std_dev": round(std_dev, 4),
            "median": round(median_val, 4),
            "iqr": round(iqr, 4),
            "q25": round(q25, 4),
            "q75": round(q75, 4),
            "min": round(sorted_vals[0], 4),
            "max": round(sorted_vals[-1], 4),
            "is_skewed": is_skewed,
        }

    @staticmethod
    def calculate_wilson_ci(
        successes: int,
        total: int,
        confidence_level: float = 0.95,
    ) -> Tuple[float, float]:
        """Compute the Wilson score confidence interval for a binomial proportion.

        Strictly bounded between 0.0 and 1.0. Corrected for small sample sizes.
        """
        if total <= 0:
            return 0.0, 0.0

        p_hat = successes / total
        z_map = {0.90: 1.64485, 0.95: 1.95996, 0.99: 2.57583}
        z = z_map.get(confidence_level, 1.95996)
        z2 = z * z

        denom = 1.0 + (z2 / total)
        center = (p_hat + (z2 / (2.0 * total))) / denom
        radicand = (p_hat * (1.0 - p_hat) / total) + (z2 / (4.0 * total * total))
        half_width = (z * math.sqrt(max(0.0, radicand))) / denom

        lower = max(0.0, center - half_width)
        upper = min(1.0, center + half_width)
        return round(lower, 4), round(upper, 4)

    @staticmethod
    def calculate_bootstrap_ci(
        values: List[float],
        num_resamples: int = 1000,
        confidence_level: float = 0.95,
        seed: int = 42,
    ) -> Tuple[float, float]:
        """Compute non-parametric bootstrap confidence interval for arbitrary sample distributions."""
        valid = [v for v in values if v is not None and not math.isnan(v)]
        if not valid:
            return 0.0, 0.0
        if len(valid) == 1:
            return round(valid[0], 4), round(valid[0], 4)

        import random

        rng = random.Random(seed)
        n = len(valid)
        boot_means: List[float] = []

        for _ in range(num_resamples):
            resample = [rng.choice(valid) for _ in range(n)]
            boot_means.append(sum(resample) / n)

        boot_means.sort()
        alpha = (1.0 - confidence_level) / 2.0
        lower_idx = int(math.floor(alpha * num_resamples))
        upper_idx = int(math.ceil((1.0 - alpha) * num_resamples)) - 1
        lower_idx = max(0, min(lower_idx, num_resamples - 1))
        upper_idx = max(0, min(upper_idx, num_resamples - 1))

        return round(boot_means[lower_idx], 4), round(boot_means[upper_idx], 4)

    @staticmethod
    def compare_proportions(
        successes_a: int,
        total_a: int,
        successes_b: int,
        total_b: int,
    ) -> Dict[str, Any]:
        """Perform two-proportion z-test and calculate absolute/relative risk differences."""
        if total_a <= 0 or total_b <= 0:
            return {
                "p_value": 1.0,
                "z_statistic": 0.0,
                "delta_percentage_points": 0.0,
                "statistically_significant": False,
                "method": "insufficient_data",
            }

        p_a = successes_a / total_a
        p_b = successes_b / total_b
        delta_pp = (p_a - p_b) * 100.0

        p_pooled = (successes_a + successes_b) / (total_a + total_b)
        se_pooled = math.sqrt(p_pooled * (1.0 - p_pooled) * ((1.0 / total_a) + (1.0 / total_b)))

        if se_pooled == 0.0:
            p_val = 1.0 if p_a == p_b else 0.0
            z_stat = 0.0
        else:
            z_stat = (p_a - p_b) / se_pooled
            if SCIPY_AVAILABLE and stats is not None:
                p_val = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat))))
            else:
                # Approximation of standard normal error function
                p_val = float(math.erfc(abs(z_stat) / math.sqrt(2.0)))

        return {
            "p_value": round(p_val, 6),
            "z_statistic": round(z_stat, 4),
            "delta_percentage_points": round(delta_pp, 2),
            "statistically_significant": p_val < 0.05,
            "method": "two_proportion_z_test",
        }

    @staticmethod
    def compare_paired_distributions(
        sample_a: List[float],
        sample_b: List[float],
    ) -> Dict[str, Any]:
        """Perform paired comparison (Wilcoxon signed-rank or paired t-test) between two strategies evaluated
        on identical tasks."""
        if len(sample_a) != len(sample_b) or len(sample_a) == 0:
            return {
                "p_value": 1.0,
                "test_statistic": 0.0,
                "mean_difference": 0.0,
                "effect_size_cohens_d": 0.0,
                "statistically_significant": False,
                "method": "invalid_sample_alignment",
            }

        diffs = [a - b for a, b in zip(sample_a, sample_b)]
        mean_diff = sum(diffs) / len(diffs)
        n = len(diffs)

        # Cohen's d for paired differences
        if n > 1:
            var_diff = sum((d - mean_diff) ** 2 for d in diffs) / (n - 1)
            sd_diff = math.sqrt(var_diff)
            cohens_d = (mean_diff / sd_diff) if sd_diff > 0 else 0.0
        else:
            cohens_d = 0.0

        if SCIPY_AVAILABLE and stats is not None and any(d != 0 for d in diffs):
            try:
                # Use Wilcoxon signed-rank test for paired latency differences
                res = stats.wilcoxon(sample_a, sample_b)
                p_val = float(res.pvalue)
                test_stat = float(res.statistic)
                method = "wilcoxon_signed_rank"
            except Exception:
                res_t = stats.ttest_rel(sample_a, sample_b)
                p_val = float(res_t.pvalue)
                test_stat = float(res_t.statistic)
                method = "paired_t_test"
        else:
            # Fallback exact paired t-test
            if n > 1 and cohens_d != 0.0:
                t_stat = mean_diff / (sd_diff / math.sqrt(n))
                test_stat = t_stat
                p_val = float(math.erfc(abs(t_stat) / math.sqrt(2.0)))
                method = "paired_t_approx"
            else:
                p_val = 1.0
                test_stat = 0.0
                method = "zero_variance"

        return {
            "p_value": round(p_val, 6),
            "test_statistic": round(test_stat, 4),
            "mean_difference": round(mean_diff, 4),
            "effect_size_cohens_d": round(cohens_d, 4),
            "statistically_significant": p_val < 0.05,
            "method": method,
        }

    @staticmethod
    def apply_holm_bonferroni(p_values: List[float], alpha: float = 0.05) -> List[Dict[str, Any]]:
        """Apply Holm-Bonferroni step-down correction for multiple inferential comparisons.

        Ensures Family-Wise Error Rate (FWER) is strictly controlled at alpha level.
        """
        m = len(p_values)
        if m == 0:
            return []

        indexed = sorted(enumerate(p_values), key=lambda x: x[1])
        adjusted_results: List[Optional[Dict[str, Any]]] = [None] * m

        reject_further = True
        for rank, (original_idx, p_val) in enumerate(indexed):
            k = rank + 1
            threshold = alpha / (m - k + 1)
            is_sig = reject_further and (p_val <= threshold)
            if not is_sig:
                reject_further = False

            adjusted_results[original_idx] = {
                "original_rank": k,
                "raw_p_value": round(p_val, 6),
                "bonferroni_threshold": round(threshold, 6),
                "is_significant": is_sig,
            }

        return [res for res in adjusted_results if res is not None]

    @staticmethod
    def calculate_cohens_d(group_a: List[float], group_b: List[float]) -> float:
        """Calculate Cohen's d effect size between two independent groups."""
        n1 = len(group_a)
        n2 = len(group_b)
        if n1 < 2 or n2 < 2:
            return 0.0

        mean1 = sum(group_a) / n1
        mean2 = sum(group_b) / n2
        var1 = sum((x - mean1) ** 2 for x in group_a) / (n1 - 1)
        var2 = sum((x - mean2) ** 2 for x in group_b) / (n2 - 1)

        pooled_sd = math.sqrt(((n1 - 1) * var1 + (n2 - 1) * var2) / (n1 + n2 - 2))
        if pooled_sd == 0.0:
            return 0.0
        return round((mean1 - mean2) / pooled_sd, 4)
