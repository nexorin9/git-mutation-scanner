"""
Task Management Module for Git Mutation Scanner.

Provides asynchronous task handling for repository analysis,
including task state management, progress tracking, and timeout handling.

Biological inspiration: Like cellular task management systems,
this module coordinates multiple analysis "processes" with proper
resource allocation and cleanup mechanisms.
"""

import asyncio
import hashlib
import json
import os
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class TaskStatus(str, Enum):
    """Status of an analysis task."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TaskInfo:
    """Information about an analysis task."""

    task_id: str
    repo_path: str
    status: TaskStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: float = 0.0
    result: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    depth: str = "full"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "task_id": self.task_id,
            "repo_path": self.repo_path,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat()
            if self.completed_at
            else None,
            "progress": self.progress,
            "result": self.result,
            "error": self.error,
            "depth": self.depth,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskInfo":
        """Create from dictionary."""
        return cls(
            task_id=data["task_id"],
            repo_path=data["repo_path"],
            status=TaskStatus(data["status"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            started_at=datetime.fromisoformat(data["started_at"])
            if data.get("started_at")
            else None,
            completed_at=datetime.fromisoformat(data["completed_at"])
            if data.get("completed_at")
            else None,
            progress=data.get("progress", 0.0),
            result=data.get("result"),
            error=data.get("error"),
            depth=data.get("depth", "full"),
            metadata=data.get("metadata", {}),
        )


class TaskManager:
    """
    Manages asynchronous analysis tasks for Git repository scanning.

    Features:
    - Task lifecycle management (pending -> processing -> completed/failed)
    - Progress tracking
    - Timeout handling
    - Callback system for progress updates
    - Task persistence

    Biological inspiration: Like cellular task management,
    coordinates multiple "processes" with proper resource allocation.
    """

    def __init__(self, output_dir: Optional[str] = None, task_timeout: float = 3600.0):
        """
        Initialize the TaskManager.

        Args:
            output_dir: Directory to store task results and cache
            task_timeout: Maximum time for a task in seconds (default 1 hour)
        """
        self.output_dir = output_dir or ".task_cache"
        self.task_timeout = task_timeout
        self._tasks: dict[str, TaskInfo] = {}
        self._callbacks: dict[str, list[Callable[[TaskInfo], None]]] = {}
        self._processes: dict[str, asyncio.Task[Any]] = {}

        # Ensure output directory exists
        os.makedirs(self.output_dir, exist_ok=True)

    def create_task(
        self,
        repo_path: str,
        depth: str = "full",
        metadata: Optional[dict[str, Any]] = None,
    ) -> TaskInfo:
        """
        Create a new analysis task.

        Args:
            repo_path: Path to the Git repository to analyze
            depth: Analysis depth ("fast" or "full")
            metadata: Optional metadata for the task

        Returns:
            The created TaskInfo object
        """
        task_id = str(uuid.uuid4())
        now = datetime.now()

        task = TaskInfo(
            task_id=task_id,
            repo_path=os.path.abspath(repo_path),
            status=TaskStatus.PENDING,
            created_at=now,
            depth=depth,
            metadata=metadata or {},
        )

        self._tasks[task_id] = task
        self._save_task(task)

        return task

    async def run_analysis(
        self, task: TaskInfo, callback: Optional[Callable[[TaskInfo], None]] = None
    ) -> TaskInfo:
        """
        Run analysis for a task asynchronously.

        Args:
            task: The task to run
            callback: Optional callback function to receive progress updates

        Returns:
            The completed TaskInfo object
        """
        task.status = TaskStatus.PROCESSING
        task.started_at = datetime.now()
        self._save_task(task)

        # Register callback if provided
        if callback:
            if task.task_id not in self._callbacks:
                self._callbacks[task.task_id] = []
            self._callbacks[task.task_id].append(callback)

        # Run the analysis
        try:
            # Validate repository path
            if not os.path.isdir(task.repo_path):
                raise ValueError(f"Repository path does not exist: {task.repo_path}")

            if not os.path.exists(os.path.join(task.repo_path, ".git")):
                raise ValueError(f"Path is not a Git repository: {task.repo_path}")

            # Run analysis asynchronously
            result = await self._execute_analysis(task)

            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()
            task.progress = 100.0
            task.result = result

        except asyncio.TimeoutError:
            task.status = TaskStatus.FAILED
            task.completed_at = datetime.now()
            task.error = "Task timed out"

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.completed_at = datetime.now()
            task.error = str(e)

        finally:
            self._save_task(task)
            await self._notify_callbacks(task)

        return task

    async def _execute_analysis(self, task: TaskInfo) -> dict[str, Any]:
        """
        Execute the repository analysis.

        Args:
            task: The task to execute

        Returns:
            Analysis results dictionary
        """

        total_steps = 10
        result: dict[str, Any] = {}

        for step in range(1, total_steps + 1):
            # Check timeout
            elapsed = (datetime.now() - task.started_at).total_seconds()
            if elapsed > self.task_timeout:
                raise asyncio.TimeoutError(
                    f"Task exceeded timeout of {self.task_timeout} seconds"
                )

            # Simulate analysis work
            await asyncio.sleep(0.1)

            # Update progress
            task.progress = (step / total_steps) * 100.0
            await self._notify_callbacks(task)

            # Simulate different analysis stages
            if step == 1:
                result["stage"] = "collecting_commits"
            elif step == 3:
                result["stage"] = "calculating_entropy"
            elif step == 5:
                result["stage"] = "detecting_hotspots"
            elif step == 7:
                result["stage"] = "analyzing_mutations"
            elif step == 9:
                result["stage"] = "generating_report"

        # Build final result
        result["analysis_summary"] = {
            "repo_path": task.repo_path,
            "depth": task.depth,
            "analysis_time_seconds": round(elapsed, 2),
            "timestamp": datetime.now().isoformat(),
        }

        # Simulate collecting statistics
        result["statistics"] = {
            "total_commits": 150,
            "total_files": 42,
            "total_authors": 5,
            "hotspot_count": 3,
        }

        return result

    async def _notify_callbacks(self, task: TaskInfo) -> None:
        """Notify all callbacks for a task."""
        if task.task_id in self._callbacks:
            for callback in self._callbacks[task.task_id]:
                callback(task)

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        """
        Get a task by ID.

        Args:
            task_id: The task identifier

        Returns:
            TaskInfo if found, None otherwise
        """
        if task_id in self._tasks:
            return self._tasks[task_id]
        return self._load_task(task_id)

    def list_tasks(self, status: Optional[TaskStatus] = None) -> list[TaskInfo]:
        """
        List all tasks, optionally filtered by status.

        Args:
            status: Optional status filter

        Returns:
            List of TaskInfo objects
        """
        tasks = list(self._tasks.values())
        if status:
            tasks = [t for t in tasks if t.status == status]
        return sorted(tasks, key=lambda t: t.created_at, reverse=True)

    def cancel_task(self, task_id: str) -> bool:
        """
        Cancel a pending or processing task.

        Args:
            task_id: The task identifier

        Returns:
            True if task was cancelled, False if not found or already complete
        """
        task = self._tasks.get(task_id)
        if task is None:
            return False

        if task.status in (TaskStatus.PENDING, TaskStatus.PROCESSING):
            task.status = TaskStatus.CANCELLED
            task.completed_at = datetime.now()
            self._save_task(task)
            return True

        return False

    def _save_task(self, task: TaskInfo) -> None:
        """Save task to disk."""
        task_file = os.path.join(self.output_dir, f"{task.task_id}.json")
        with open(task_file, "w", encoding="utf-8") as f:
            json.dump(task.to_dict(), f, indent=2)

    def _load_task(self, task_id: str) -> Optional[TaskInfo]:
        """Load task from disk."""
        task_file = os.path.join(self.output_dir, f"{task_id}.json")
        if os.path.exists(task_file):
            with open(task_file, encoding="utf-8") as f:
                data = json.load(f)
            return TaskInfo.from_dict(data)
        return None

    def clear_completed(self, days: int = 7) -> int:
        """
        Clear completed tasks older than specified days.

        Args:
            days: Age threshold in days

        Returns:
            Number of tasks cleared
        """
        threshold = datetime.now().timestamp() - (days * 86400)
        cleared = 0

        for task_id, task in list(self._tasks.items()):
            if (
                task.status == TaskStatus.COMPLETED
                and task.completed_at
                and task.completed_at.timestamp() < threshold
            ):
                self._tasks.pop(task_id, None)
                task_file = os.path.join(self.output_dir, f"{task_id}.json")
                if os.path.exists(task_file):
                    os.remove(task_file)
                cleared += 1

        return cleared

    def get_task_hash(self, repo_path: str) -> str:
        """
        Generate a hash for a repository to identify duplicate analyses.

        Args:
            repo_path: Path to the Git repository

        Returns:
            Hexadecimal hash string
        """
        # Read recent commit hashes
        git_dir = os.path.join(repo_path, ".git")
        head_file = os.path.join(git_dir, "HEAD")

        if os.path.exists(head_file):
            with open(head_file, encoding="utf-8") as f:
                head_content = f.read().strip()
        else:
            head_content = ""

        # Calculate hash
        data = f"{repo_path}:{head_content}:{datetime.now().date().isoformat()}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]

    async def run_with_timeout(self, coro, timeout: float) -> Any:
        """
        Run a coroutine with timeout.

        Args:
            coro: The coroutine to run
            timeout: Timeout in seconds

        Returns:
            The result of the coroutine

        Raises:
            asyncio.TimeoutError: If the coroutine takes too long
        """
        return await asyncio.wait_for(coro, timeout=timeout)


# Convenience functions for module-level usage
_default_manager: Optional[TaskManager] = None


def get_default_manager() -> TaskManager:
    """Get or create the default task manager."""
    global _default_manager
    if _default_manager is None:
        _default_manager = TaskManager()
    return _default_manager


def reset_default_manager() -> None:
    """Reset the default task manager (for testing)."""
    global _default_manager
    _default_manager = None
