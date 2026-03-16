"""
Mutation Spectrum Analyzer Module.

Provides functionality to analyze mutation patterns in Git repositories,
applying biological mutation concepts to code changes.

Mutation types inspired by biological mutations:
- Insertion: Adding new code (like gene insertion)
- Deletion: Removing code (like gene deletion)
- Substitution: Replacing code (like point mutation)
- Duplication: Duplicating code (like gene duplication)
- Frameshift: Sequential modifications altering the "reading frame"
"""

from collections import defaultdict
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional


class MutationType(Enum):
    """Types of mutations applied to code changes."""

    INSERTION = "insertion"  # New code added
    DELETION = "deletion"  # Code removed
    SUBSTITUTION = "substitution"  # Code replaced (modified)
    DUPLICATION = "duplication"  # Code duplicated
    RENAMING = "renaming"  # File renamed
    FRAMESHIFT = "frame_shift"  # Sequential modifications


@dataclass
class MutationSignature:
    """
    Represents the mutation signature for a single file.

    Modelled after biological mutation signature - a pattern of
    mutations that can indicate underlying processes.
    """

    file_path: str
    insertion_count: int = 0
    deletion_count: int = 0
    substitution_count: int = 0
    duplication_count: int = 0
    renaming_count: int = 0
    total_mutations: int = 0

    @property
    def substitution_rate(self) -> float:
        """Return substitution rate (modified files / total)."""
        if self.total_mutations == 0:
            return 0.0
        return self.substitution_count / self.total_mutations

    @property
    def insertion_rate(self) -> float:
        """Return insertion rate (new files / total)."""
        if self.total_mutations == 0:
            return 0.0
        return self.insertion_count / self.total_mutations

    @property
    def deletion_rate(self) -> float:
        """Return deletion rate (deleted files / total)."""
        if self.total_mutations == 0:
            return 0.0
        return self.deletion_count / self.total_mutations

    def to_dict(self) -> dict[str, Any]:
        """Convert signature to dictionary."""
        return {
            "file_path": self.file_path,
            "insertion_count": self.insertion_count,
            "deletion_count": self.deletion_count,
            "substitution_count": self.substitution_count,
            "duplication_count": self.duplication_count,
            "renaming_count": self.renaming_count,
            "total_mutations": self.total_mutations,
            "substitution_rate": self.substitution_rate,
            "insertion_rate": self.insertion_rate,
            "deletion_rate": self.deletion_rate,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MutationSignature":
        """Create MutationSignature from dictionary."""
        return cls(
            file_path=data["file_path"],
            insertion_count=data.get("insertion_count", 0),
            deletion_count=data.get("deletion_count", 0),
            substitution_count=data.get("substitution_count", 0),
            duplication_count=data.get("duplication_count", 0),
            renaming_count=data.get("renaming_count", 0),
            total_mutations=data.get("total_mutations", 0),
        )


@dataclass
class MutationPattern:
    """
    Represents a detected mutation pattern.

    Modelled after biological mutation patterns - recurring
    sequences of mutations that suggest specific processes.
    """

    pattern_name: str  # Biological metaphor name
    file_path: str
    occurrences: int
    description: str
    severity: str = "medium"  # low, medium, high, critical

    def to_dict(self) -> dict[str, Any]:
        """Convert pattern to dictionary."""
        return {
            "pattern_name": self.pattern_name,
            "file_path": self.file_path,
            "occurrences": self.occurrences,
            "description": self.description,
            "severity": self.severity,
        }


class MutationAnalyzer:
    """
    Analyzes mutation patterns in Git repositories.

    Applies biological mutation concepts to code changes:
    - Files are like organisms
    - Commits are generations
    - Changes are mutations

    Mutation spectrum analysis helps identify files with:
    - High instability (frequent changes)
    - Complex change patterns (multiple mutation types)
    - Recurring problematic patterns
    """

    def __init__(self, file_changes: Optional[dict[str, list[Any]]] = None):
        """
        Initialize the MutationAnalyzer.

        Args:
            file_changes: Dict mapping file paths to change lists
                         (can be from GitAnalyzer.collect_file_changes())
        """
        self.file_changes = file_changes or {}
        self._mutation_signatures: dict[str, MutationSignature] = {}
        self._mutation_patterns: list[MutationPattern] = []

    def set_file_changes(
        self, file_changes: dict[str, list[Any]]
    ) -> "MutationAnalyzer":
        """
        Set file changes data for analysis.

        Args:
            file_changes: Dict mapping file paths to modification lists

        Returns:
            Self for method chaining
        """
        self.file_changes = file_changes
        self._mutation_signatures = {}
        self._mutation_patterns = []
        return self

    def extract_mutation_signatures(
        self, file_changes: Optional[dict[str, list[Any]]] = None
    ) -> dict[str, MutationSignature]:
        """
        Extract mutation signatures for all files.

        A mutation signature is like a "fingerprint" of how a file
        has changed over time - what types of mutations it typically
        experiences.

        Args:
            file_changes: Optional dict mapping file paths to change lists.
                         If provided, will set file_changes before extracting.

        Returns:
            Dict mapping file paths to MutationSignature objects
        """
        if file_changes is not None:
            self.file_changes = file_changes
        self._mutation_signatures = {}

        for file_path, changes in self.file_changes.items():
            signature = MutationSignature(file_path=file_path)

            for change in changes:
                # Map change types to mutation types
                change_type = getattr(change, "change_type", None)
                if change_type is None:
                    # Handle raw dict data
                    type_name = (
                        change.get("change_type", "")
                        if isinstance(change, dict)
                        else ""
                    )
                    if type_name == "added":
                        signature.insertion_count += 1
                    elif type_name == "deleted":
                        signature.deletion_count += 1
                    elif type_name in ("modified", "modify"):
                        signature.substitution_count += 1
                    elif type_name == "renamed":
                        signature.renaming_count += 1
                    elif type_name == "copied":
                        signature.duplication_count += 1
                    else:
                        signature.substitution_count += 1  # Default to substitution
                else:
                    # Handle FileChange objects
                    type_value = (
                        change_type.value
                        if hasattr(change_type, "value")
                        else str(change_type)
                    )

                    if type_value in ("added", "add"):
                        signature.insertion_count += 1
                    elif type_value in ("deleted", "delete"):
                        signature.deletion_count += 1
                    elif type_value in ("modified", "modify"):
                        signature.substitution_count += 1
                    elif type_value in ("renamed", "rename"):
                        signature.renaming_count += 1
                    elif type_value in ("copied", "copy"):
                        signature.duplication_count += 1
                    else:
                        signature.substitution_count += 1

                signature.total_mutations += 1

            self._mutation_signatures[file_path] = signature

        return self._mutation_signatures

    def calculate_mutation_frequency(self) -> dict[str, float]:
        """
        Calculate frequency of each mutation type across all files.

        Returns:
            Dict mapping mutation type names to their frequencies
        """
        if not self._mutation_signatures:
            self.extract_mutation_signatures()

        # Total counts per mutation type
        type_counts: dict[str, int] = defaultdict(int)
        total_muts = 0

        for signature in self._mutation_signatures.values():
            type_counts["insertion"] += signature.insertion_count
            type_counts["deletion"] += signature.deletion_count
            type_counts["substitution"] += signature.substitution_count
            type_counts["duplication"] += signature.duplication_count
            type_counts["renaming"] += signature.renaming_count
            total_muts += signature.total_mutations

        # Calculate frequencies
        frequencies = {}
        for mut_type, count in type_counts.items():
            frequencies[mut_type] = count / total_muts if total_muts > 0 else 0.0

        return frequencies

    def detect_mutation_patterns(self) -> list[MutationPattern]:
        """
        Detect recurring mutation patterns in files.

        Biological inspiration: Specific mutation patterns can indicate
        underlying processes (e.g., UV light causes C->T mutations).

        Detected patterns:
        - frame_shift: Sequential modifications altering file structure
        - gene_duplication: Repeated code blocks added
        - nonsense_mutation: frequent deletions without additions
        - missense_mutation: frequent small substitutions
        - operon: Multiple related changes in same commit

        Returns:
            List of detected MutationPattern objects
        """
        self._mutation_patterns = []

        for file_path, changes in self.file_changes.items():
            patterns = self._detect_patterns_for_file(file_path, changes)
            self._mutation_patterns.extend(patterns)

        return self._mutation_patterns

    def _detect_patterns_for_file(
        self, file_path: str, changes: list[Any]
    ) -> list[MutationPattern]:
        """Detect patterns for a single file."""
        patterns: list[MutationPattern] = []

        if len(changes) < 2:
            return patterns

        # Count change types
        add_count = 0
        delete_count = 0
        modify_count = 0
        rename_count = 0

        for change in changes:
            type_value = ""
            if hasattr(change, "change_type"):
                type_value = (
                    change.change_type.value
                    if hasattr(change.change_type, "value")
                    else str(change.change_type)
                )
            elif isinstance(change, dict):
                type_value = change.get("change_type", "")

            if type_value in ("added", "add"):
                add_count += 1
            elif type_value in ("deleted", "delete"):
                delete_count += 1
            elif type_value in ("modified", "modify"):
                modify_count += 1
            elif type_value in ("renamed", "rename"):
                rename_count += 1

        total = len(changes)

        # Pattern: frameshift (frame_shift) - consecutive modifications
        # Biological: Insertions/deletions not in multiples of 3 shift reading frame
        # Code: Sequential modifications that break cohesion
        if modify_count >= 3 and total >= 4:
            patterns.append(
                MutationPattern(
                    pattern_name="frame_shift",
                    file_path=file_path,
                    occurrences=modify_count,
                    description="Sequential modifications suggest file instability or refactoring chaos",
                    severity="high" if modify_count >= 5 else "medium",
                )
            )

        # Pattern: nonsense_mutation - frequent deletions
        # Biological: Stop codon creates truncated protein
        # Code:cessive deletions without replacement
        if delete_count > 0 and total > 1:
            deletion_ratio = delete_count / total
            if deletion_ratio > 0.4:
                patterns.append(
                    MutationPattern(
                        pattern_name="nonsense_mutation",
                        file_path=file_path,
                        occurrences=delete_count,
                        description="High deletion rate suggests file deprecation or cleanup",
                        severity="low" if delete_count < 3 else "medium",
                    )
                )

        # Pattern: gene_duplication - repeated additions
        # Biological: Gene duplication creates redundant copies
        # Code: Repeated code blocks or features added
        if add_count >= 3:
            patterns.append(
                MutationPattern(
                    pattern_name="gene_duplication",
                    file_path=file_path,
                    occurrences=add_count,
                    description="Multiple additions suggest feature creep or copy-paste patterns",
                    severity="medium",
                )
            )

        # Pattern: operon - multiple change types in short time
        # Biological: Co-regulated gene clusters
        # Code: File touched for multiple unrelated reasons
        change_types_present = sum(
            [add_count > 0, delete_count > 0, modify_count > 0, rename_count > 0]
        )
        if change_types_present >= 3:
            patterns.append(
                MutationPattern(
                    pattern_name="operon",
                    file_path=file_path,
                    occurrences=change_types_present,
                    description="Multiple change types suggest mixed-purpose commits or unclear responsibility",
                    severity="medium",
                )
            )

        # Pattern: point_mutation - frequent small substitutions
        # Biological: Single base changes
        # Code: Small, frequent modifications
        if modify_count >= 2 and total <= 5:
            patterns.append(
                MutationPattern(
                    pattern_name="point_mutation",
                    file_path=file_path,
                    occurrences=modify_count,
                    description="Frequent small modifications suggest ongoing maintenance or bug fixes",
                    severity="low",
                )
            )

        return patterns

    def get_high_mutation_files(self, threshold: float = 0.5) -> list[str]:
        """
        Get files with mutation frequency above threshold.

        Args:
            threshold: Minimum mutation rate (0.0 - 1.0)

        Returns:
            List of file paths with high mutation rates
        """
        if not self._mutation_signatures:
            self.extract_mutation_signatures()

        high_mut_files = []
        for file_path, signature in self._mutation_signatures.items():
            if signature.total_mutations > 0:
                # High mutation = mostly substitutions and deletions
                problematic = signature.substitution_count + signature.deletion_count
                rate = problematic / signature.total_mutations
                if rate >= threshold:
                    high_mut_files.append(file_path)

        return high_mut_files

    def calculate_mutation_complexity(self, file_path: str) -> float:
        """
        Calculate mutation complexity for a file.

        Complexity = number of different mutation types / total mutations

        Args:
            file_path: Path to the file

        Returns:
            Complexity score (0.0 - 1.0)
        """
        if file_path not in self._mutation_signatures:
            # Try to extract signatures
            self.extract_mutation_signatures()
            if file_path not in self._mutation_signatures:
                return 0.0

        sig = self._mutation_signatures[file_path]
        if sig.total_mutations == 0:
            return 0.0

        # Count active mutation types
        active_types = sum(
            [
                sig.insertion_count > 0,
                sig.deletion_count > 0,
                sig.substitution_count > 0,
                sig.duplication_count > 0,
                sig.renaming_count > 0,
            ]
        )

        # Normalize by total types
        return active_types / 5.0

    def generate_mutation_spectrum(self) -> dict[str, Any]:
        """
        Generate a full mutation spectrum summary.

        Like a biological mutation spectrum showing mutation types
        distribution across the genome.

        Returns:
            Dict with:
            - global_frequency: Overall mutation type frequencies (Dict[str, float])
            - per_file_signatures: Mutation signature per file (Dict[str, Dict])
            - detected_patterns: List of detected patterns (List[Dict])
        """
        return {
            "global_frequency": self.calculate_mutation_frequency(),
            "per_file_signatures": {
                fp: sig.to_dict() for fp, sig in self._mutation_signatures.items()
            },
            "detected_patterns": [p.to_dict() for p in self._mutation_patterns],
        }

    def get_statistics(self) -> dict[str, Any]:
        """
        Get summary statistics about mutations.

        Returns:
            Dict with mutation statistics
        """
        if not self._mutation_signatures:
            self.extract_mutation_signatures()

        total_files = len(self._mutation_signatures)
        if total_files == 0:
            return {
                "total_files": 0,
                "total_mutations": 0,
                "avg_mutations_per_file": 0.0,
                "high_mutation_files": 0,
            }

        total_mutations = sum(
            s.total_mutations for s in self._mutation_signatures.values()
        )
        avg_mutations = total_mutations / total_files

        high_mut_files = len(self.get_high_mutation_files())

        return {
            "total_files": total_files,
            "total_mutations": total_mutations,
            "avg_mutations_per_file": round(avg_mutations, 2),
            "high_mutation_files": high_mut_files,
            "mutation_patterns_found": len(self._mutation_patterns),
        }

    def analyze(self, file_changes: dict[str, list[Any]]) -> dict[str, Any]:
        """
        convenience method to run full analysis.

        Args:
            file_changes: Dict mapping file paths to change lists

        Returns:
            Complete analysis results
        """
        self.set_file_changes(file_changes)
        self.extract_mutation_signatures()
        self.detect_mutation_patterns()

        return {
            "signatures": {
                fp: sig.to_dict() for fp, sig in self._mutation_signatures.items()
            },
            "patterns": [p.to_dict() for p in self._mutation_patterns],
            "statistics": self.get_statistics(),
            "spectrum": self.generate_mutation_spectrum(),
        }


def analyze_mutation_spectrum(
    file_changes: dict[str, list[Any]],
    output_format: str = "dict",
) -> dict[str, Any]:
    """
    Convenience function to analyze mutation spectrum.

    Args:
        file_changes: Dict mapping file paths to change lists
        output_format: Output format ("dict" or "spectrum")

    Returns:
        Analysis results
    """
    analyzer = MutationAnalyzer(file_changes)
    analyzer.extract_mutation_signatures()
    analyzer.detect_mutation_patterns()

    if output_format == "spectrum":
        return analyzer.generate_mutation_spectrum()
    return analyzer.analyze(file_changes)
