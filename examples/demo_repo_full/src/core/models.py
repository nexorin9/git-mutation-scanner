"""
Core data models for Git Mutation Scanner.
"""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import List, Dict, Optional

class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass
class Commit:
    """Represents a Git commit."""
    hash: str
    author: str
    timestamp: datetime
    message: str

@dataclass
class FileChange:
    """Represents a change to a file."""
    file_path: str
    change_type: str
    added_lines: int
    removed_lines: int
    size: int

# Modified on commit 1

# Modified on commit 4

# Modified on commit 7

# Modified on commit 14

# Modified on commit 16

# Modified on commit 18

# Modified on commit 19

# Modified on commit 20

# Modified on commit 21

# Modified on commit 23

# Modified on commit 25

# Modified on commit 26

# Modified on commit 27

# Modified on commit 28

# Modified on commit 31

# Modified on commit 33

# Modified on commit 38

# Modified on commit 40

# Modified on commit 43

# Modified on commit 48
# Commit 1
# Commit 2
# Commit 3
# Commit 4
# Commit 5
# Commit 6
# Commit 7
# Commit 8
# Commit 9
# Commit 10
# Commit 11
# Commit 12
# Commit 13
# Commit 14
# Commit 15
# Commit 16
# Commit 17
# Commit 18
# Commit 19
# Commit 20
# Commit 21
# Commit 22
# Commit 23
# Commit 24
# Commit 25
# Commit 26
# Commit 27
# Commit 28
# Commit 29
# Commit 30
# Commit 31
# Commit 32
# Commit 33
# Commit 34
# Commit 35
# Commit 36
# Commit 37
# Commit 38
# Commit 39
# Commit 40
# Commit 41
# Commit 42
# Commit 43
# Commit 44
# Commit 45
# Commit 46
# Commit 47
# Commit 48
# Commit 49
# Commit 50
