"""
Sample Repository Generator Module.

Creates sample Git repositories with various mutation patterns for
testing and demonstration purposes. Generates repositories with:
- Low entropy (stable) patterns
- High entropy (unstable) patterns
- Mixed patterns
- Bug fix records
"""

import hashlib
import os
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Optional


@dataclass
class Developer:
    """Represents a developer who can make commits."""

    name: str
    email: str


# Default developers for simulation
DEFAULT_DEVELOPERS = [
    Developer("Alice Smith", "alice@example.com"),
    Developer("Bob Johnson", "bob@example.com"),
    Developer("Charlie Brown", "charlie@example.com"),
]


class SampleRepository:
    """
    Generates sample Git repositories with various mutation patterns.

    Modelled after biological evolution - creates repositories with
    different "species" of development patterns (stable, unstable, mixed).
    """

    def __init__(
        self,
        repo_path: str,
        developers: Optional[list[Developer]] = None,
        base_date: Optional[datetime] = None,
    ):
        """
        Initialize the sample repository generator.

        Args:
            repo_path: Path where the repository will be created
            developers: List of developers to simulate commits from
            base_date: Reference date for generating commit timestamps
        """
        self.repo_path = os.path.abspath(repo_path)
        self.developers = developers or DEFAULT_DEVELOPERS
        self.base_date = base_date or datetime.now()
        self._file_contents: dict[str, list[str]] = {}  # file_path -> lines
        self._commits_data: list[dict] = []  # Store commit data for simulation
        self._created_files: dict[str, int] = {}  # file_path -> version

    def initialize_repo(self) -> str:
        """
        Initialize the repository directory.

        Creates the repo directory and initializes it as a Git repo.

        Returns:
            Absolute path to the repository
        """
        os.makedirs(self.repo_path, exist_ok=True)
        os.chdir(self.repo_path)

        # Initialize git repo
        os.system("git init > /dev/null 2>&1")
        os.system('git config user.email "test@example.com"')
        os.system('git config user.name "Test User"')

        return self.repo_path

    def _get_random_file(self) -> str:
        """Get a random file path for mutation."""
        if not self._file_contents:
            return self._create_new_file()
        return random.choice(list(self._file_contents.keys()))

    def _create_new_file(self) -> str:
        """Create a new file with initial content."""
        filename = f"src/module_{len(self._file_contents) + 1}.py"
        lines = [
            f'"""Module {len(self._file_contents) + 1}."""',
            "",
            "def main():",
            "    pass",
            "",
            "if __name__ == '__main__':",
            "    main()",
        ]
        self._file_contents[filename] = lines
        self._created_files[filename] = 1
        return filename

    def _add_line(self, filename: str) -> None:
        """Add a line to a file."""
        if filename not in self._file_contents:
            self._file_contents[filename] = []
        insert_pos = random.randint(0, len(self._file_contents[filename]))
        self._file_contents[filename].insert(
            insert_pos, f"    # Added line {random.randint(1, 1000)}"
        )
        self._created_files[filename] = self._created_files.get(filename, 0) + 1

    def _delete_line(self, filename: str) -> None:
        """Delete a line from a file."""
        if self._file_contents.get(filename):
            delete_pos = random.randint(0, len(self._file_contents[filename]) - 1)
            self._file_contents[filename].pop(delete_pos)
            self._created_files[filename] = self._created_files.get(filename, 0) + 1

    def _modify_line(self, filename: str) -> None:
        """Modify a line in a file."""
        if self._file_contents.get(filename):
            modify_pos = random.randint(0, len(self._file_contents[filename]) - 1)
            self._file_contents[filename][modify_pos] = (
                f"    # Modified line {random.randint(1, 1000)}"
            )
            self._created_files[filename] = self._created_files.get(filename, 0) + 1

    def _get_developer(self) -> Developer:
        """Get a random developer for the commit."""
        return random.choice(self.developers)

    def simulate_development(
        self,
        num_commits: int = 50,
        pattern: str = "mixed",
        repo_name: str = "sample",
    ) -> list[dict]:
        """
        Simulate development activity in the repository.

        Creates commits with different patterns based on the specified pattern type.
        Simulates biological evolution with different selection pressures.

        Args:
            num_commits: Number of commits to simulate
            pattern: Type of pattern - "stable", "unstable", "mixed", "buggy"
            repo_name: Name identifier for the repository type

        Returns:
            List of commit data dictionaries
        """
        os.makedirs(self.repo_path, exist_ok=True)
        old_cwd = os.getcwd()
        try:
            os.chdir(self.repo_path)

            # Configure git
            os.system("git init > /dev/null 2>&1")
            os.system('git config user.email "test@example.com"')
            os.system('git config user.name "Test User"')

            # Clear previous state
            self._file_contents = {}
            self._commits_data = []
            self._created_files = {}

            # Initialize with some core files
            for _ in range(3):
                self._create_new_file()

            # Pattern-specific configuration
            pattern_configs = {
                "stable": {
                    "insert_prob": 0.1,
                    "delete_prob": 0.05,
                    "modify_prob": 0.15,
                },
                "unstable": {
                    "insert_prob": 0.4,
                    "delete_prob": 0.3,
                    "modify_prob": 0.3,
                },
                "mixed": {
                    "insert_prob": 0.25,
                    "delete_prob": 0.15,
                    "modify_prob": 0.25,
                },
                "buggy": {
                    "insert_prob": 0.3,
                    "delete_prob": 0.2,
                    "modify_prob": 0.35,
                    "bug_inject_rate": 0.4,
                },
            }
            config = pattern_configs.get(pattern, pattern_configs["mixed"])

            # Generate commits
            for i in range(num_commits):
                developer = self._get_developer()
                commit_date = self.base_date - timedelta(days=num_commits - i)

                # Determine file(s) to modify
                if self._file_contents:
                    # Sometimes modify multiple files (simulating related changes)
                    num_files = 1
                    if random.random() < 0.3:
                        num_files = random.randint(2, 4)

                    files_to_modify = random.sample(
                        list(self._file_contents.keys()),
                        min(num_files, len(self._file_contents)),
                    )
                else:
                    files_to_modify = [self._create_new_file()]

                # Apply mutations
                messages = []
                for filepath in files_to_modify:
                    action = random.random()

                    if action < config.get("insert_prob", 0.25):
                        self._add_line(filepath)
                        messages.append(f"Add functionality to {filepath}")
                    elif action < config.get("insert_prob", 0.25) + config.get(
                        "delete_prob", 0.15
                    ):
                        self._delete_line(filepath)
                        messages.append(f"Cleanup {filepath}")
                    else:
                        self._modify_line(filepath)
                        messages.append(f"Update {filepath}")

                # Check for bug injection (buggy pattern)
                is_bug_inject = random.random() < config.get("bug_inject_rate", 0.1)
                bug_suffix = " [bug: #123]" if is_bug_inject else ""
                message = "; ".join(messages) + bug_suffix

                # Write files and commit
                self._write_files()
                self._create_git_commit(developer, message, commit_date)

                # Track commit data
                commit_hash = self._generate_commit_hash(message, commit_date)
                self._commits_data.append(
                    {
                        "hash": commit_hash,
                        "developer": developer.name,
                        "message": message,
                        "date": commit_date,
                        "files": files_to_modify,
                        "is_bug": is_bug_inject,
                    }
                )

        finally:
            os.chdir(old_cwd)

        return self._commits_data

    def _write_files(self) -> None:
        """Write current file contents to disk."""
        for filepath, lines in self._file_contents.items():
            os.makedirs(
                os.path.dirname(filepath) if "/" in filepath else ".", exist_ok=True
            )
            with open(filepath, "w") as f:
                f.write("\n".join(lines) + "\n")

    def _create_git_commit(
        self,
        developer: Developer,
        message: str,
        date: datetime,
    ) -> None:
        """
        Create a Git commit with the given data.

        Args:
            developer: Developer making the commit
            message: Commit message
            date: Commit date
        """
        # Stage all changes
        os.system("git add . > /dev/null 2>&1")

        # Create commit with author date
        env_vars = f"GIT_AUTHOR_DATE='{date.isoformat()}' GIT_COMMITTER_DATE='{date.isoformat()}'"
        cmd = (
            f'{env_vars} git commit --author="{developer.name} <{developer.email}>" '
            f'-m "{message}" > /dev/null 2>&1'
        )
        os.system(cmd)

    def _generate_commit_hash(self, message: str, date: datetime) -> str:
        """Generate a deterministic hash for a commit."""
        data = f"{message}:{date.isoformat()}"
        return hashlib.sha256(data.encode()).hexdigest()[:8]

    def inject_various_mutations(self) -> list[dict]:
        """
        Inject various mutation patterns into the repository.

        Creates specific mutation scenarios:
        - Frame shift: consecutive modifications
        - Nonsense mutation: high deletion rate
        - Gene duplication: repeated additions
        - Operon: multiple change types in one commit

        Returns:
            List of commit data for injected mutations
        """
        mutations = []

        # Frame shift mutation: consecutive modifications to same file
        if self._file_contents:
            target = random.choice(list(self._file_contents.keys()))
            for i in range(4):
                commit_date = self.base_date - timedelta(hours=i)
                self._modify_line(target)
                self._write_files()
                commit_hash = self._generate_commit_hash(
                    f"Frame shift modification {i}", commit_date
                )
                self._create_git_commit(
                    self._get_developer(), f"Frame shift modification {i}", commit_date
                )
                mutations.append(
                    {
                        "hash": commit_hash,
                        "type": "frame_shift",
                        "file": target,
                        "date": commit_date,
                    }
                )

        # Nonsense mutation: high deletion rate
        if self._file_contents:
            target = random.choice(list(self._file_contents.keys()))
            for i in range(3):
                commit_date = self.base_date - timedelta(hours=10 + i)
                self._delete_line(target)
                self._write_files()
                commit_hash = self._generate_commit_hash(
                    f"Nonsense mutation {i}", commit_date
                )
                self._create_git_commit(
                    self._get_developer(), f"Nonsense mutation {i}", commit_date
                )
                mutations.append(
                    {
                        "hash": commit_hash,
                        "type": "nonsense_mutation",
                        "file": target,
                        "date": commit_date,
                    }
                )

        # Gene duplication: repeated additions
        for i in range(3):
            commit_date = self.base_date - timedelta(hours=20 + i)
            new_file = self._create_new_file()
            self._write_files()
            commit_hash = self._generate_commit_hash(
                f"Gene duplication {i}", commit_date
            )
            self._create_git_commit(
                self._get_developer(), f"Gene duplication: add {new_file}", commit_date
            )
            mutations.append(
                {
                    "hash": commit_hash,
                    "type": "gene_duplication",
                    "file": new_file,
                    "date": commit_date,
                }
            )

        return mutations

    def add_bug_fixes(self) -> list[dict]:
        """
        Add bug fix records to the repository.

        Creates commits that simulate bug detection and fixes,
        linking them to previous potentially buggy commits.

        Returns:
            List of bug fix commit data
        """
        bug_fixes: list[dict[str, Any]] = []

        if not self._commits_data:
            return bug_fixes

        # Find commits that could have introduced bugs
        bug_inducing_commits = [c for c in self._commits_data if c.get("is_bug", False)]

        if not bug_inducing_commits:
            # If no bug-inducing commits, create some
            bug_inducing_commits = self._commits_data[-3:]

        for _i, bug_commit in enumerate(bug_inducing_commits):
            fix_date = bug_commit["date"] + timedelta(days=random.randint(1, 7))
            fix_file = bug_commit.get("files", [None])[0] or random.choice(
                list(self._file_contents.keys())
                if self._file_contents
                else ["src/bug.py"]
            )

            # Simulate bug fix
            if fix_file in self._file_contents:
                self._modify_line(fix_file)
            else:
                self._file_contents[fix_file] = [
                    '"""Fixed module."""',
                    "",
                    "def fixed_function():",
                    "    return True",
                ]
            self._write_files()

            commit_hash = self._generate_commit_hash(
                f"Fix bug from {bug_commit['hash']}", fix_date
            )
            self._create_git_commit(
                self._get_developer(),
                f"Fix bug from {bug_commit['hash']} in {fix_file}",
                fix_date,
            )

            bug_fixes.append(
                {
                    "hash": commit_hash,
                    "bug_commit_hash": bug_commit["hash"],
                    "file": fix_file,
                    "date": fix_date,
                    "fix_author": self._get_developer().name,
                }
            )

        return bug_fixes

    def get_stats(self) -> dict[str, Any]:
        """
        Get statistics about the repository.

        Returns:
            Dict with repository statistics
        """
        stats: dict[str, Any] = {
            "total_commits": len(self._commits_data),
            "total_files": len(self._file_contents),
            "files": list(self._file_contents.keys()),
            "authors": {},
            "mutations": {},
        }

        # Count commits per author
        for commit in self._commits_data:
            author = commit.get("developer", "Unknown")
            stats["authors"][author] = stats["authors"].get(author, 0) + 1

        # Count mutation types
        for commit in self._commits_data:
            if commit.get("is_bug"):
                stats["mutations"]["bug_introducing"] = (
                    stats["mutations"].get("bug_introducing", 0) + 1
                )

        return stats

    def create_for_testing(
        self,
        name: str = "test",
        num_commits: int = 30,
    ) -> dict[str, Any]:
        """
        Create a repository specifically for testing.

        Generates a repository with a known pattern that can be
        reliably tested.

        Args:
            name: Name identifier for the test repo
            num_commits: Number of commits to generate

        Returns:
            Dict with repo path and statistics
        """
        repo_path = os.path.join(self.repo_path, f"repo_{name}")
        os.makedirs(repo_path, exist_ok=True)

        old_cwd = os.getcwd()
        try:
            self.initialize_repo()
            self.simulate_development(
                num_commits=num_commits,
                pattern="mixed",
                repo_name=name,
            )

            stats = self.get_stats()
            stats["path"] = repo_path

            return stats
        finally:
            os.chdir(old_cwd)

    def generate_stable_repo(self, path: str, num_commits: int = 20) -> dict:
        """
        Generate a stable repository with low churn.

        Args:
            path: Path to create repository
            num_commits: Number of commits

        Returns:
            Repository statistics
        """
        old_path = self.repo_path
        self.repo_path = path
        try:
            os.makedirs(path, exist_ok=True)
            self.initialize_repo()
            self.simulate_development(num_commits, pattern="stable")
            return self.get_stats()
        finally:
            self.repo_path = old_path

    def generate_unstable_repo(self, path: str, num_commits: int = 40) -> dict:
        """
        Generate an unstable repository with high churn.

        Args:
            path: Path to create repository
            num_commits: Number of commits

        Returns:
            Repository statistics
        """
        old_path = self.repo_path
        self.repo_path = path
        try:
            os.makedirs(path, exist_ok=True)
            self.initialize_repo()
            self.simulate_development(num_commits, pattern="unstable")
            return self.get_stats()
        finally:
            self.repo_path = old_path

    def generate_full_pattern_repo(
        self,
        path: str,
        num_commits: int = 50,
    ) -> dict:
        """
        Generate a repository with full mutation pattern simulation.

        Includes stable development, mutation injection, and bug fixes.

        Args:
            path: Path to create repository
            num_commits: Base number of commits

        Returns:
            Repository statistics
        """
        old_path = self.repo_path
        self.repo_path = path
        try:
            os.makedirs(path, exist_ok=True)
            self.initialize_repo()

            # Base development
            self.simulate_development(num_commits, pattern="mixed")

            # Inject mutations
            self.inject_various_mutations()

            # Add bug fixes
            self.add_bug_fixes()

            return self.get_stats()
        finally:
            self.repo_path = old_path


def generate_sample_repos(
    output_dir: str, repo_configs: Optional[list[dict]] = None
) -> dict[str, dict]:
    """
    Generate multiple sample repositories with different patterns.

    Args:
        output_dir: Directory to create repositories in
        repo_configs: List of repo configurations

    Returns:
        Dict mapping repo names to their statistics
    """
    if repo_configs is None:
        repo_configs = [
            {"name": "stable", "commits": 20, "pattern": "stable"},
            {"name": "unstable", "commits": 40, "pattern": "unstable"},
            {"name": "mixed", "commits": 30, "pattern": "mixed"},
            {"name": "full", "commits": 50, "pattern": "mixed"},
        ]

    results = {}

    for config in repo_configs:
        repo_name = config["name"]
        repo_path = os.path.join(output_dir, "sample_repos", repo_name)

        generator = SampleRepository(repo_path)
        generator.repo_path = repo_path

        os.makedirs(repo_path, exist_ok=True)
        generator.initialize_repo()
        generator.simulate_development(
            num_commits=config["commits"],
            pattern=config["pattern"],
            repo_name=repo_name,
        )

        # For full pattern, add mutations
        if config["pattern"] == "mixed":
            generator.inject_various_mutations()
            generator.add_bug_fixes()

        results[repo_name] = generator.get_stats()

    return results


# Convenience functions
def create_stable_sample(
    path: str,
    num_commits: int = 20,
    developers: Optional[list[Developer]] = None,
) -> dict:
    """Create a stable sample repository."""
    gen = SampleRepository(path, developers=developers)
    gen.initialize_repo()
    gen.simulate_development(num_commits, pattern="stable")
    return gen.get_stats()


def create_unstable_sample(
    path: str,
    num_commits: int = 40,
    developers: Optional[list[Developer]] = None,
) -> dict:
    """Create an unstable sample repository."""
    gen = SampleRepository(path, developers=developers)
    gen.initialize_repo()
    gen.simulate_development(num_commits, pattern="unstable")
    return gen.get_stats()


def create_mixed_sample(
    path: str,
    num_commits: int = 30,
    developers: Optional[list[Developer]] = None,
) -> dict:
    """Create a mixed pattern sample repository."""
    gen = SampleRepository(path, developers=developers)
    gen.initialize_repo()
    gen.simulate_development(num_commits, pattern="mixed")
    gen.inject_various_mutations()
    gen.add_bug_fixes()
    return gen.get_stats()
