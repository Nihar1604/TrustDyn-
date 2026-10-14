"""Core utility functions shared across services and orchestration engines."""

import re


def normalize_capability(capability_str: str) -> str:
    """Normalize a capability string for robust matching across casing and separators.

    Examples:
        'Data Analysis' -> 'data_analysis'
        'DATA_ANALYSIS' -> 'data_analysis'
        'data-analysis' -> 'data_analysis'
    """
    cleaned = re.sub(r"[\s\-]+", "_", capability_str.strip().lower())
    return cleaned
