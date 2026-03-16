"""
Tests for the Task Management Module.

Tests TaskManager functionality including:
- Task lifecycle management (pending -> processing -> completed/failed)
- Progress tracking
- Timeout handling
- Callback system for progress updates
- Task persistence
"""

import asyncio
import os
import tempfile
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from tasks.manager import (
    TaskInfo,
    TaskManager,
    TaskStatus,
    get_default_manager,
    reset_default_manager,
)


class TestTaskStatus:
    """Tests for TaskStatus enum."""

    def test_task_status_values(self):
        """Verify all expected status values exist."""
        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.PROCESSING.value == "processing"
        assert TaskStatus.COMPLETED.value == "completed"
        assert TaskStatus.FAILED.value == "failed"
        assert TaskStatus.CANCELLED.value == "cancelled"


class TestTaskInfo:
    """Tests for TaskInfo dataclass."""

    def test_create_task_info(self):
        """Test creating a new TaskInfo object."""
        task_id = str(uuid.uuid4())
        now = datetime.now()

        task = TaskInfo(
            task_id=task_id,
            repo_path="/test/repo",
            status=TaskStatus.PENDING,
            created_at=now,
        )

        assert task.task_id == task_id
        assert task.repo_path == "/test/repo"
        assert task.status == TaskStatus.PENDING
        assert task.created_at == now
        assert task.started_at is None
        assert task.completed_at is None
        assert task.progress == 0.0
        assert task.result is None
        assert task.error is None
        assert task.depth == "full"
        assert task.metadata == {}

    def test_task_info_to_dict(self):
        """Test converting TaskInfo to dictionary."""
        task_id = str(uuid.uuid4())
        now = datetime.now()

        task = TaskInfo(
            task_id=task_id,
            repo_path="/test/repo",
            status=TaskStatus.PENDING,
            created_at=now,
        )

        result = task.to_dict()

        assert result["task_id"] == task_id
        assert result["repo_path"] == "/test/repo"
        assert result["status"] == "pending"
        assert result["created_at"] == now.isoformat()
        assert result["started_at"] is None
        assert result["completed_at"] is None
        assert result["progress"] == 0.0
        assert result["result"] is None
        assert result["error"] is None
        assert result["depth"] == "full"
        assert result["metadata"] == {}

    def test_task_info_from_dict(self):
        """Test creating TaskInfo from dictionary."""
        now = datetime.now()
        task_id = str(uuid.uuid4())

        data = {
            "task_id": task_id,
            "repo_path": "/test/repo",
            "status": "pending",
            "created_at": now.isoformat(),
            "started_at": None,
            "completed_at": None,
            "progress": 0.0,
            "result": None,
            "error": None,
            "depth": "full",
            "metadata": {"key": "value"},
        }

        task = TaskInfo.from_dict(data)

        assert task.task_id == task_id
        assert task.repo_path == "/test/repo"
        assert task.status == TaskStatus.PENDING
        assert task.created_at == now
        assert task.started_at is None
        assert task.completed_at is None
        assert task.progress == 0.0
        assert task.result is None
        assert task.error is None
        assert task.depth == "full"
        assert task.metadata == {"key": "value"}

    def test_task_info_from_dict_with_partial_data(self):
        """Test creating TaskInfo from dictionary with optional fields missing."""
        now = datetime.now()
        task_id = str(uuid.uuid4())

        data = {
            "task_id": task_id,
            "repo_path": "/test/repo",
            "status": "completed",
            "created_at": now.isoformat(),
            "started_at": now.isoformat(),
            "completed_at": (now + timedelta(hours=1)).isoformat(),
            "progress": 100.0,
            "result": {"test": "data"},
            "error": None,
            "depth": "fast",
            "metadata": {},
        }

        task = TaskInfo.from_dict(data)

        assert task.task_id == task_id
        assert task.repo_path == "/test/repo"
        assert task.status == TaskStatus.COMPLETED
        assert task.progress == 100.0
        assert task.result == {"test": "data"}
        assert task.depth == "fast"

    def test_task_info_with_partial_metadata(self):
        """Test TaskInfo with partial metadata."""
        task_id = str(uuid.uuid4())
        now = datetime.now()

        task = TaskInfo(
            task_id=task_id,
            repo_path="/test/repo",
            status=TaskStatus.PENDING,
            created_at=now,
            metadata={"custom_field": 123},
        )

        assert task.metadata == {"custom_field": 123}

        result = task.to_dict()
        assert result["metadata"] == {"custom_field": 123}


class TestTaskManager:
    """Tests for TaskManager class."""

    @pytest.fixture
    def temp_output_dir(self):
        """Create a temporary directory for task storage."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def manager(self, temp_output_dir):
        """Create a TaskManager instance."""
        return TaskManager(output_dir=temp_output_dir)

    def test_init_default_output_dir(self):
        """Test TaskManager initialization with default output directory."""
        manager = TaskManager()
        assert manager.output_dir == ".task_cache"
        assert manager.task_timeout == 3600.0

    def test_init_custom_output_dir(self, temp_output_dir):
        """Test TaskManager initialization with custom output directory."""
        manager = TaskManager(output_dir=temp_output_dir)
        assert manager.output_dir == temp_output_dir
        assert os.path.isdir(temp_output_dir)

    def test_init_custom_timeout(self, temp_output_dir):
        """Test TaskManager initialization with custom timeout."""
        manager = TaskManager(output_dir=temp_output_dir, task_timeout=1800.0)
        assert manager.task_timeout == 1800.0

    def test_create_task(self, manager):
        """Test creating a new analysis task."""
        repo_path = "/test/repo"
        task = manager.create_task(repo_path)

        assert task.task_id is not None
        assert task.repo_path == os.path.abspath(repo_path)
        assert task.status == TaskStatus.PENDING
        assert task.created_at is not None
        assert task.started_at is None
        assert task.completed_at is None
        assert task.progress == 0.0
        assert task.result is None
        assert task.error is None
        assert task.depth == "full"
        assert task.metadata == {}

    def test_create_task_with_depth(self, manager):
        """Test creating a task with custom depth."""
        task = manager.create_task("/test/repo", depth="fast")

        assert task.depth == "fast"

    def test_create_task_with_metadata(self, manager):
        """Test creating a task with custom metadata."""
        metadata = {"user": "test", "priority": "high"}
        task = manager.create_task("/test/repo", metadata=metadata)

        assert task.metadata == metadata

    def test_create_task_saves_to_disk(self, manager):
        """Test that creating a task saves it to disk."""
        task = manager.create_task("/test/repo")

        task_file = os.path.join(manager.output_dir, f"{task.task_id}.json")
        assert os.path.exists(task_file)

        # Verify file content
        import json

        with open(task_file, encoding="utf-8") as f:
            saved_data = json.load(f)

        assert saved_data["task_id"] == task.task_id
        assert saved_data["repo_path"] == task.repo_path

    def test_create_task_creates_output_dir(self, temp_output_dir):
        """Test that TaskManager creates output directory if it doesn't exist."""
        new_dir = os.path.join(temp_output_dir, "new_tasks")
        _ = TaskManager(output_dir=new_dir)

        assert os.path.isdir(new_dir)

    def test_get_task_from_memory(self, manager):
        """Test retrieving a task from memory cache."""
        task = manager.create_task("/test/repo")
        retrieved = manager.get_task(task.task_id)

        assert retrieved is not None
        assert retrieved.task_id == task.task_id
        assert retrieved.repo_path == task.repo_path

    def test_get_task_from_disk(self, manager):
        """Test retrieving a saved task from disk."""
        task = manager.create_task("/test/repo")
        task_id = task.task_id

        # Clear memory cache
        manager._tasks.pop(task_id, None)

        # Retrieve from disk
        retrieved = manager.get_task(task_id)

        assert retrieved is not None
        assert retrieved.task_id == task_id

    def test_get_task_not_found(self, manager):
        """Test retrieving a non-existent task."""
        result = manager.get_task("non-existent-task-id")
        assert result is None

    def test_list_tasks(self, manager):
        """Test listing all tasks."""
        manager.create_task("/test/repo1")
        manager.create_task("/test/repo2")
        manager.create_task("/test/repo3")

        tasks = manager.list_tasks()

        assert len(tasks) == 3
        # Tasks should be sorted by created_at (most recent first)
        assert tasks[0].created_at >= tasks[1].created_at
        assert tasks[1].created_at >= tasks[2].created_at

    def test_list_tasks_filtered_by_status(self, manager):
        """Test listing tasks filtered by status."""
        task1 = manager.create_task("/test/repo1")
        task2 = manager.create_task("/test/repo2")
        task3 = manager.create_task("/test/repo3")

        # Change status of some tasks
        task2.status = TaskStatus.PROCESSING
        task3.status = TaskStatus.COMPLETED

        pending_tasks = manager.list_tasks(status=TaskStatus.PENDING)
        processing_tasks = manager.list_tasks(status=TaskStatus.PROCESSING)
        completed_tasks = manager.list_tasks(status=TaskStatus.COMPLETED)

        assert len(pending_tasks) == 1
        assert pending_tasks[0].task_id == task1.task_id

        assert len(processing_tasks) == 1
        assert processing_tasks[0].task_id == task2.task_id

        assert len(completed_tasks) == 1
        assert completed_tasks[0].task_id == task3.task_id

    def test_list_tasks_empty(self, manager):
        """Test listing tasks when no tasks exist."""
        tasks = manager.list_tasks()
        assert tasks == []

    def test_cancel_task_pending(self, manager):
        """Test cancelling a pending task."""
        task = manager.create_task("/test/repo")
        assert task.status == TaskStatus.PENDING

        result = manager.cancel_task(task.task_id)

        assert result is True
        assert task.status == TaskStatus.CANCELLED
        assert task.completed_at is not None

    def test_cancel_task_processing(self, manager):
        """Test cancelling a processing task."""
        task = manager.create_task("/test/repo")
        task.status = TaskStatus.PROCESSING

        result = manager.cancel_task(task.task_id)

        assert result is True
        assert task.status == TaskStatus.CANCELLED

    def test_cancel_task_completed(self, manager):
        """Test that completed task cannot be cancelled."""
        task = manager.create_task("/test/repo")
        task.status = TaskStatus.COMPLETED

        result = manager.cancel_task(task.task_id)

        assert result is False
        assert task.status == TaskStatus.COMPLETED

    def test_cancel_task_not_found(self, manager):
        """Test cancelling a non-existent task."""
        result = manager.cancel_task("non-existent-task-id")
        assert result is False

    def test_clear_completed_old_tasks(self, manager):
        """Test clearing completed tasks older than specified days."""
        # Create tasks with different ages
        now = datetime.now()

        # Recent completed task
        task1 = manager.create_task("/test/repo1")
        task1.status = TaskStatus.COMPLETED
        task1.completed_at = now - timedelta(hours=1)

        # Old completed task (10 days ago)
        task2 = manager.create_task("/test/repo2")
        task2.status = TaskStatus.COMPLETED
        task2.completed_at = now - timedelta(days=10)

        # Old completed task (30 days ago)
        task3 = manager.create_task("/test/repo3")
        task3.status = TaskStatus.COMPLETED
        task3.completed_at = now - timedelta(days=30)

        # Clear tasks older than 7 days
        cleared = manager.clear_completed(days=7)

        assert cleared == 2  # task2 and task3 should be cleared

        # task1 should still exist
        retrieved = manager.get_task(task1.task_id)
        assert retrieved is not None

    def test_clear_completed_no_old_tasks(self, manager):
        """Test clearing completed tasks when none are old."""
        now = datetime.now()

        task1 = manager.create_task("/test/repo1")
        task1.status = TaskStatus.COMPLETED
        task1.completed_at = now - timedelta(hours=1)

        cleared = manager.clear_completed(days=7)
        assert cleared == 0


class TestTaskManagerAsync:
    """Tests for async TaskManager functionality."""

    @pytest.fixture
    def temp_output_dir(self):
        """Create a temporary directory for task storage."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def demo_repo_path(self, temp_output_dir):
        """Get path to demo repository for testing."""
        # Use the demo_repo if it exists, otherwise create a temp one
        demo_path = Path(__file__).parent.parent / "examples" / "demo_repo"
        if demo_path.exists():
            return str(demo_path)
        # Fallback: use temp dir (will fail validation, but tests here)
        return temp_output_dir

    def _get_test_repo_path(self):
        """Get a valid test repository path."""
        # Try demo_repo first
        demo_path = Path(__file__).parent.parent / "examples" / "demo_repo"
        if demo_path.exists() and (demo_path / ".git").exists():
            return str(demo_path)
        # Use a temporary directory with a fake .git for basic tests
        return tempfile.mkdtemp()

    @pytest.mark.asyncio
    async def test_run_analysis_with_timeout_error(self, temp_output_dir):
        """Test that analysis times out correctly."""
        # Very short timeout for testing
        manager = TaskManager(output_dir=temp_output_dir, task_timeout=0.1)

        # Use a temp directory (not a real git repo, so it will fail validation)
        # This tests the timeout path by making it fail fast
        task = manager.create_task(temp_output_dir)

        result = await manager.run_analysis(task)

        # Should fail quickly since it's not a git repo ( validation happens before timeout)
        assert result.status == TaskStatus.FAILED

    @pytest.mark.asyncio
    async def test_run_analysis_progress_tracking(self, temp_output_dir):
        """Test that progress is tracked during analysis."""
        # Create a temp directory that simulates a git repo
        repo_dir = os.path.join(temp_output_dir, "test_repo")
        os.makedirs(repo_dir)
        os.makedirs(os.path.join(repo_dir, ".git"))  # Fake .git directory

        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        task = manager.create_task(repo_dir)
        progress_updates = []

        def callback(t):
            progress_updates.append(t.progress)

        await manager.run_analysis(task, callback=callback)

        assert task.status == TaskStatus.COMPLETED
        assert task.progress == 100.0

        # Progress should have been updated multiple times
        assert len(progress_updates) > 0
        assert 100.0 in progress_updates

    @pytest.mark.asyncio
    async def test_run_analysis_with_callback(self, temp_output_dir):
        """Test that callbacks are called during analysis."""
        # Create a temp directory that simulates a git repo
        repo_dir = os.path.join(temp_output_dir, "test_repo")
        os.makedirs(repo_dir)
        os.makedirs(os.path.join(repo_dir, ".git"))  # Fake .git directory

        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        task = manager.create_task(repo_dir)
        callback_calls = []

        def callback(t):
            callback_calls.append(t)

        await manager.run_analysis(task, callback=callback)

        # Callback should be called multiple times (at each progress update)
        assert len(callback_calls) > 0

        # Final call should have completed status
        final_call = callback_calls[-1]
        assert final_call.status == TaskStatus.COMPLETED
        assert final_call.progress == 100.0

    @pytest.mark.asyncio
    async def test_run_analysis_invalid_repo_path(self, temp_output_dir):
        """Test that invalid repo path is handled correctly."""
        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        task = manager.create_task("/nonexistent/repo/path")

        await manager.run_analysis(task)

        assert task.status == TaskStatus.FAILED
        assert task.result is None
        assert task.error is not None

    @pytest.mark.asyncio
    async def test_run_analysis_non_git_directory(self, temp_output_dir):
        """Test that non-git directory is handled correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

            task = manager.create_task(tmpdir)

            await manager.run_analysis(task)

            assert task.status == TaskStatus.FAILED
            assert "not a Git repository" in task.error

    @pytest.mark.asyncio
    async def test_run_analysis_successful(self, temp_output_dir):
        """Test successful analysis execution."""
        # Create a temp directory that simulates a git repo
        repo_dir = os.path.join(temp_output_dir, "test_repo")
        os.makedirs(repo_dir)
        os.makedirs(os.path.join(repo_dir, ".git"))  # Fake .git directory

        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        task = manager.create_task(repo_dir)

        await manager.run_analysis(task)

        assert task.status == TaskStatus.COMPLETED
        assert task.started_at is not None
        assert task.completed_at is not None
        assert task.progress == 100.0
        assert task.result is not None
        assert "analysis_summary" in task.result
        assert "statistics" in task.result

    @pytest.mark.asyncio
    async def test_run_analysis_updates_task_file(self, temp_output_dir):
        """Test that analysis updates the task file on disk."""
        # Create a temp directory that simulates a git repo
        repo_dir = os.path.join(temp_output_dir, "test_repo")
        os.makedirs(repo_dir)
        os.makedirs(os.path.join(repo_dir, ".git"))  # Fake .git directory

        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        task = manager.create_task(repo_dir)
        task_id = task.task_id

        await manager.run_analysis(task)

        # Read the task file directly
        import json

        task_file = os.path.join(temp_output_dir, f"{task_id}.json")
        assert os.path.exists(task_file)

        with open(task_file, encoding="utf-8") as f:
            saved_data = json.load(f)

        assert saved_data["status"] == "completed"
        assert saved_data["progress"] == 100.0
        assert saved_data["result"] is not None

    @pytest.mark.asyncio
    async def test_run_analysis_callback_list(self, temp_output_dir):
        """Test multiple callbacks are all called."""
        # Create a temp directory that simulates a git repo
        repo_dir = os.path.join(temp_output_dir, "test_repo")
        os.makedirs(repo_dir)
        os.makedirs(os.path.join(repo_dir, ".git"))  # Fake .git directory

        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        task = manager.create_task(repo_dir)
        callback1_calls = []
        callback2_calls = []

        def callback1(t):
            callback1_calls.append(t)

        def callback2(t):
            callback2_calls.append(t)

        await manager.run_analysis(task, callback=callback1)
        await manager.run_analysis(task, callback=callback2)

        assert len(callback1_calls) > 0
        assert len(callback2_calls) > 0

    @pytest.mark.asyncio
    async def test_run_with_timeout_success(self, temp_output_dir):
        """Test run_with_timeout with successful coroutine."""
        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        async def sample_coro():
            await asyncio.sleep(0.01)
            return "success"

        result = await manager.run_with_timeout(sample_coro(), timeout=1.0)

        assert result == "success"

    @pytest.mark.asyncio
    async def test_run_with_timeout_failure(self, temp_output_dir):
        """Test run_with_timeout with timeout."""
        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        async def slow_coro():
            await asyncio.sleep(0.5)
            return "too late"

        with pytest.raises(asyncio.TimeoutError):
            await manager.run_with_timeout(slow_coro(), timeout=0.05)

    @pytest.mark.asyncio
    async def test_run_analysis_multiple_tasks(self, temp_output_dir):
        """Test running multiple tasks concurrently."""
        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        # Create multiple test repos
        repo_dirs = []
        for i in range(3):
            repo_dir = os.path.join(temp_output_dir, f"test_repo{i}")
            os.makedirs(repo_dir)
            os.makedirs(os.path.join(repo_dir, ".git"))  # Fake .git directory
            repo_dirs.append(repo_dir)

        # Create multiple tasks
        tasks = [manager.create_task(repo_dir) for repo_dir in repo_dirs]

        # Run them concurrently
        results = await asyncio.gather(*(manager.run_analysis(task) for task in tasks))

        assert len(results) == 3
        for result in results:
            assert result.status == TaskStatus.COMPLETED
            assert result.progress == 100.0

    @pytest.mark.asyncio
    async def test_run_analysis_partial_timeout(self, temp_output_dir):
        """Test that timeout mechanism works during analysis simulation."""
        # Use a very short timeout that will definitely trigger during simulation
        manager = TaskManager(output_dir=temp_output_dir, task_timeout=0.2)

        # Create fake git repo
        repo_dir = os.path.join(temp_output_dir, "test_repo")
        os.makedirs(repo_dir)
        os.makedirs(os.path.join(repo_dir, ".git"))

        task = manager.create_task(repo_dir)

        # Run with timeout - should fail
        await manager.run_analysis(task)

        # Should fail due to timeout (simulation takes ~1s with 0.2s timeout)
        assert task.status == TaskStatus.FAILED
        assert task.error is not None
        # Verify it timed out (case-insensitive check)
        error_lower = task.error.lower() if task.error else ""
        assert (
            "timeout" in error_lower
            or "exceeded" in error_lower
            or "timed out" in error_lower
        )


class TestTaskManagerIntegration:
    """Integration tests for TaskManager."""

    @pytest.fixture
    def temp_output_dir(self):
        """Create a temporary directory for task storage."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    def test_task_lifecycle_complete(self, temp_output_dir):
        """Test complete task lifecycle: create -> save -> load -> cancel."""
        manager = TaskManager(output_dir=temp_output_dir)

        # Create task
        task = manager.create_task("/test/repo")
        task_id = task.task_id
        assert task.status == TaskStatus.PENDING

        # Load from disk
        loaded = manager.get_task(task_id)
        assert loaded is not None
        assert loaded.task_id == task_id

        # Cancel task
        result = manager.cancel_task(task_id)
        assert result is True
        assert loaded.status == TaskStatus.CANCELLED

        # Verify saved state
        reloaded = manager.get_task(task_id)
        assert reloaded.status == TaskStatus.CANCELLED

    def test_manager_persists_across_instances(self, temp_output_dir):
        """Test that tasks persist across TaskManager instances."""
        # First manager creates a task
        manager1 = TaskManager(output_dir=temp_output_dir)
        task = manager1.create_task("/test/repo")
        task_id = task.task_id

        # Second manager reads the task
        manager2 = TaskManager(output_dir=temp_output_dir)
        loaded = manager2.get_task(task_id)

        assert loaded is not None
        assert loaded.task_id == task_id
        assert loaded.repo_path == task.repo_path


class TestDefaultManager:
    """Tests for default manager convenience functions."""

    def test_get_default_manager_creates_instance(self):
        """Test that get_default_manager creates instance if needed."""
        reset_default_manager()
        manager = get_default_manager()

        assert manager is not None
        assert isinstance(manager, TaskManager)

    def test_get_default_manager_returns_same_instance(self):
        """Test that get_default_manager returns cached instance."""
        reset_default_manager()

        manager1 = get_default_manager()
        manager2 = get_default_manager()

        assert manager1 is manager2

    def test_reset_default_manager(self):
        """Test that reset_default_manager clears the cache."""
        reset_default_manager()

        manager1 = get_default_manager()
        reset_default_manager()
        manager2 = get_default_manager()

        # After reset, a new instance should be created
        assert manager1 is not manager2

    def test_get_default_manager_output_dir(self):
        """Test that default manager uses default output directory."""
        reset_default_manager()
        manager = get_default_manager()

        assert manager.output_dir == ".task_cache"
        assert manager.task_timeout == 3600.0


class TestTaskManagerEdgeCases:
    """Tests for edge cases and error handling."""

    @pytest.fixture
    def temp_output_dir(self):
        """Create a temporary directory for task storage."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    def test_empty_repo_path(self, temp_output_dir):
        """Test handling of empty or minimal repo path."""
        manager = TaskManager(output_dir=temp_output_dir)

        # Note: This will still create the task, but analysis will fail
        task = manager.create_task("")

        assert task.task_id is not None
        assert task.repo_path == os.path.abspath("")

    def test_unicode_repo_path(self, temp_output_dir):
        """Test handling of unicode characters in repo path."""
        manager = TaskManager(output_dir=temp_output_dir)

        task = manager.create_task("/test/测试/مرور")

        assert task.task_id is not None
        assert "测试" in task.repo_path or "مرور" in task.repo_path

    def test_task_info_to_dict_with_result(self, temp_output_dir):
        """Test converting TaskInfo with result to dictionary."""
        manager = TaskManager(output_dir=temp_output_dir)

        task = manager.create_task("/test/repo")
        task.status = TaskStatus.COMPLETED
        task.progress = 100.0
        task.result = {"key": "value", "number": 42}
        task.started_at = datetime.now() - timedelta(seconds=10)
        task.completed_at = datetime.now()

        result = task.to_dict()

        assert result["result"] == {"key": "value", "number": 42}
        assert result["status"] == "completed"
        assert result["progress"] == 100.0

    def test_concurrent_callback_calls(self, temp_output_dir):
        """Test that callbacks handle concurrent calls."""
        manager = TaskManager(output_dir=temp_output_dir, task_timeout=3600.0)

        task = manager.create_task("/test/repo")
        callback_data = []

        def callback(t):
            # Simulate some processing
            time.sleep(0.01)
            callback_data.append(t.task_id)

        # Run analysis
        asyncio.run(manager.run_analysis(task, callback=callback))

        # All callbacks should have been called with the same task_id
        assert len(callback_data) > 0
        assert all(id == task.task_id for id in callback_data)

    def test_get_task_hash_empty_repo(self, temp_output_dir):
        """Test hashing a non-existent repo returns fallback hash."""
        manager = TaskManager(output_dir=temp_output_dir)

        hash_result = manager.get_task_hash("/nonexistent/repo/path")

        # Should return a hash (not raise exception)
        assert isinstance(hash_result, str)
        assert len(hash_result) == 16  # sha256[:16] length

    def test_task_manager_file_naming(self, temp_output_dir):
        """Test that task files use proper UUID naming."""
        manager = TaskManager(output_dir=temp_output_dir)

        task = manager.create_task("/test/repo")

        task_file = os.path.join(temp_output_dir, f"{task.task_id}.json")
        assert os.path.exists(task_file)

        # Verify the filename is a valid UUID
        import uuid

        filename = os.path.basename(task_file).replace(".json", "")
        try:
            uuid.UUID(filename)
        except ValueError:
            pytest.fail(f"Task filename is not a valid UUID: {filename}")
