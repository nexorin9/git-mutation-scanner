"""Configuration module for Git Mutation Scanner.

This module provides configuration loading, validation, and management
for the mutation scanner tool. Supports YAML configuration files with
command-line argument override.
"""

import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

try:
    import yaml
except ImportError:
    print(
        "Error: PyYAML is required. Install with: pip install pyyaml", file=sys.stderr
    )
    yaml = None


# Default configuration
DEFAULT_CONFIG = {
    "repository": {
        "max_depth": None,
        "full_analysis": False,
        "start_date": None,
        "end_date": None,
    },
    "hotspot": {
        "min_churn_threshold": 2.0,
        "min_changes": 3,
        "entropy_threshold": 0.5,
        "mutation_threshold": 0.4,
        "weights": {
            "entropy": 0.3,
            "mutation": 0.3,
            "recent": 0.2,
            "author_entropy": 0.2,
        },
        "time_decay": {
            "half_life_days": 30,
        },
    },
    "analysis": {
        "include_authors": True,
        "calculate_mutations": True,
        "calculate_entropy": True,
    },
    "output": {
        "format": "text",
        "verbose": False,
        "output_dir": None,
    },
    "visualization": {
        "enabled": True,
        "format": "png",
        "figure_size": {"width": 10, "height": 6},
    },
    "statistics": {
        "perform_significance_test": True,
        "alpha": 0.05,
        "bonferroni_correction": True,
    },
    "cache": {
        "enabled": True,
        "cache_dir": ".cache",
        "duration_days": 7,
    },
}

# Required configuration keys
REQUIRED_KEYS = ["repository", "hotspot", "output"]


@dataclass
class TimeDecayConfig:
    """Configuration for time decay calculations."""

    half_life_days: float = 30.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TimeDecayConfig":
        """Create config from dictionary."""
        return cls(half_life_days=data.get("half_life_days", 30.0))


@dataclass
class WeightConfig:
    """Configuration for weight multipliers."""

    entropy: float = 0.3
    mutation: float = 0.3
    recent: float = 0.2
    author_entropy: float = 0.2

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WeightConfig":
        """Create config from dictionary."""
        return cls(
            entropy=data.get("entropy", 0.3),
            mutation=data.get("mutation", 0.3),
            recent=data.get("recent", 0.2),
            author_entropy=data.get("author_entropy", 0.2),
        )


@dataclass
class HotspotConfig:
    """Configuration for hotspot detection."""

    min_churn_threshold: float = 2.0
    min_changes: int = 3
    entropy_threshold: float = 0.5
    mutation_threshold: float = 0.4
    weights: WeightConfig = field(default_factory=WeightConfig)
    time_decay: TimeDecayConfig = field(default_factory=TimeDecayConfig)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HotspotConfig":
        """Create config from dictionary."""
        return cls(
            min_churn_threshold=data.get("min_churn_threshold", 2.0),
            min_changes=data.get("min_changes", 3),
            entropy_threshold=data.get("entropy_threshold", 0.5),
            mutation_threshold=data.get("mutation_threshold", 0.4),
            weights=WeightConfig.from_dict(data.get("weights", {})),
            time_decay=TimeDecayConfig.from_dict(data.get("time_decay", {})),
        )


@dataclass
class RepositoryConfig:
    """Configuration for repository scanning."""

    max_depth: Optional[int] = None
    full_analysis: bool = False
    start_date: Optional[str] = None
    end_date: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RepositoryConfig":
        """Create config from dictionary."""
        return cls(
            max_depth=data.get("max_depth"),
            full_analysis=data.get("full_analysis", False),
            start_date=data.get("start_date"),
            end_date=data.get("end_date"),
        )


@dataclass
class AnalysisConfig:
    """Configuration for analysis options."""

    include_authors: bool = True
    calculate_mutations: bool = True
    calculate_entropy: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AnalysisConfig":
        """Create config from dictionary."""
        return cls(
            include_authors=data.get("include_authors", True),
            calculate_mutations=data.get("calculate_mutations", True),
            calculate_entropy=data.get("calculate_entropy", True),
        )


@dataclass
class OutputConfig:
    """Configuration for output formatting."""

    format: str = "text"
    verbose: bool = False
    output_dir: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "OutputConfig":
        """Create config from dictionary."""
        return cls(
            format=data.get("format", "text"),
            verbose=data.get("verbose", False),
            output_dir=data.get("output_dir"),
        )


@dataclass
class VisualizationConfig:
    """Configuration for visualization generation."""

    enabled: bool = True
    format: str = "png"
    figure_width: int = 10
    figure_height: int = 6

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VisualizationConfig":
        """Create config from dictionary."""
        figure_size = data.get("figure_size", {})
        return cls(
            enabled=data.get("enabled", True),
            format=data.get("format", "png"),
            figure_width=figure_size.get("width", 10),
            figure_height=figure_size.get("height", 6),
        )


@dataclass
class StatisticsConfig:
    """Configuration for statistical analysis."""

    perform_significance_test: bool = True
    alpha: float = 0.05
    bonferroni_correction: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StatisticsConfig":
        """Create config from dictionary."""
        return cls(
            perform_significance_test=data.get("perform_significance_test", True),
            alpha=data.get("alpha", 0.05),
            bonferroni_correction=data.get("bonferroni_correction", True),
        )


@dataclass
class CacheConfig:
    """Configuration for result caching."""

    enabled: bool = True
    cache_dir: str = ".cache"
    duration_days: int = 7

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CacheConfig":
        """Create config from dictionary."""
        return cls(
            enabled=data.get("enabled", True),
            cache_dir=data.get("cache_dir", ".cache"),
            duration_days=data.get("duration_days", 7),
        )


@dataclass
class Config:
    """Main configuration class for Git Mutation Scanner."""

    repository: RepositoryConfig = field(default_factory=RepositoryConfig)
    hotspot: HotspotConfig = field(default_factory=HotspotConfig)
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    visualization: VisualizationConfig = field(default_factory=VisualizationConfig)
    statistics: StatisticsConfig = field(default_factory=StatisticsConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)

    # Additional metadata
    config_path: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        """Convert config to dictionary."""
        return {
            "repository": asdict(self.repository),
            "hotspot": asdict(self.hotspot),
            "analysis": asdict(self.analysis),
            "output": asdict(self.output),
            "visualization": asdict(self.visualization),
            "statistics": asdict(self.statistics),
            "cache": asdict(self.cache),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Config":
        """Create config from dictionary."""
        return cls(
            repository=RepositoryConfig.from_dict(data.get("repository", {})),
            hotspot=HotspotConfig.from_dict(data.get("hotspot", {})),
            analysis=AnalysisConfig.from_dict(data.get("analysis", {})),
            output=OutputConfig.from_dict(data.get("output", {})),
            visualization=VisualizationConfig.from_dict(data.get("visualization", {})),
            statistics=StatisticsConfig.from_dict(data.get("statistics", {})),
            cache=CacheConfig.from_dict(data.get("cache", {})),
        )

    @classmethod
    def load(cls, config_path: Optional[str] = None) -> "Config":
        """
        Load configuration from file.

        Args:
            config_path: Path to YAML config file. If None, uses default config.

        Returns:
            Config instance with loaded values

        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config is invalid
        """
        # Start with defaults
        config_data = DEFAULT_CONFIG.copy()

        # Load from file if specified
        if config_path:
            loaded_data = _load_yaml_config(config_path)
            if loaded_data:
                config_data = _merge_dicts(config_data, loaded_data)

        # Validate required sections
        _validate_config(config_data)

        return cls.from_dict(config_data)

    def save(self, config_path: str) -> None:
        """
        Save current configuration to file.

        Args:
            config_path: Path to save configuration file

        Raises:
            ImportError: If PyYAML is not available
        """
        if yaml is None:
            raise ImportError(
                "PyYAML is required for saving config. Install with: pip install pyyaml"
            )

        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(self.to_dict(), f, default_flow_style=False, sort_keys=False)

    def override(self, **kwargs: Any) -> "Config":
        """
        Create a new config with overrides.

        Args:
            **kwargs: Configuration overrides

        Returns:
            New Config instance with overridden values
        """
        new_config = self.from_dict(self.to_dict())

        # Apply overrides
        for key, value in kwargs.items():
            if hasattr(new_config, key):
                setattr(new_config, key, value)

        return new_config


def _load_yaml_config(path: str) -> Optional[dict[str, Any]]:
    """
    Load configuration from YAML file.

    Args:
        path: Path to YAML file

    Returns:
        Dictionary with config values, or None if file doesn't exist
    """
    if yaml is None:
        print("Warning: PyYAML not available, using default config", file=sys.stderr)
        return None

    path = Path(path)
    if not path.exists():
        return None

    try:
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except yaml.YAMLError as e:
        print(f"Warning: Failed to parse config file {path}: {e}", file=sys.stderr)
        return None


def _merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """
    Recursively merge two dictionaries.

    Args:
        base: Base dictionary
        override: Dictionary with override values

    Returns:
        Merged dictionary
    """
    result = base.copy()

    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _merge_dicts(result[key], value)
        else:
            result[key] = value

    return result


def _validate_config(config: dict[str, Any]) -> None:
    """
    Validate configuration data.

    Args:
        config: Configuration dictionary

    Raises:
        ValueError: If configuration is invalid
    """
    # Check required sections
    for section in REQUIRED_KEYS:
        if section not in config:
            raise ValueError(f"Missing required configuration section: {section}")

    # Validate hotspot config
    hotspot = config.get("hotspot", {})
    if hotspot.get("min_churn_threshold", 0) < 0:
        raise ValueError("hotspot.min_churn_threshold must be non-negative")
    if hotspot.get("min_changes", 0) < 1:
        raise ValueError("hotspot.min_changes must be at least 1")

    # Validate weights
    weights = hotspot.get("weights", {})
    weight_sum = sum(weights.values())
    if abs(weight_sum - 1.0) > 0.01:
        print(f"Warning: Weight sum is {weight_sum:.2f}, expected 1.0", file=sys.stderr)

    # Validate statistics config
    stats = config.get("statistics", {})
    alpha = stats.get("alpha", 0.05)
    if not 0 < alpha < 1:
        raise ValueError("statistics.alpha must be between 0 and 1")

    # Validate output config
    output = config.get("output", {})
    valid_formats = {"text", "json", "html"}
    if output.get("format") not in valid_formats:
        raise ValueError(f"output.format must be one of {valid_formats}")


def create_default_config(path: str) -> None:
    """
    Create a default configuration file.

    Args:
        path: Path where to create the default config

    Raises:
        ImportError: If PyYAML is not available
    """
    if yaml is None:
        raise ImportError(
            "PyYAML is required for creating config. Install with: pip install pyyaml"
        )

    config_path = Path(path)
    config_path.parent.mkdir(parents=True, exist_ok=True)

    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(DEFAULT_CONFIG, f, default_flow_style=False, sort_keys=False)
        f.write("\n# End of default configuration\n")


# Convenience function for loading config
def load_config(config_path: Optional[str] = None) -> Config:
    """
    Load configuration from file or return defaults.

    Args:
        config_path: Optional path to config file

    Returns:
        Config instance
    """
    return Config.load(config_path)
