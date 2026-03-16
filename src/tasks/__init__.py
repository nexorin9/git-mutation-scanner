"""
Task Management Module for Git Mutation Scanner.

Provides asynchronous task handling for repository analysis,
including task state management, progress tracking, and timeout handling.

Biological inspiration: Like cellular task management systems,
this module coordinates multiple analysis "processes" with proper
resource allocation and cleanup mechanisms.
"""

from tasks.manager import TaskManager, TaskStatus

__all__ = ["TaskManager", "TaskStatus"]
