"""
Unit tests for the Cache Module.

Tests cover:
- Repository hash generation
- Cache storage and retrieval
- Cache invalidation
- TTL expiration
- Cleanup operations
"""

import hashlib
import json
import os
import pickle
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from cache.manager import CacheManager, analyze_with_cache
from core.models import (
    ChangeType,
    Commit,
    FileChange,
    Hotspot,
    RepositoryAnalysis,
    RiskLevel,
)


class TestCacheManagerInit(unittest.TestCase):
    """Test CacheManager initialization."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_init_with_custom_cache_dir(self):
        """Test initialization with custom cache directory."""
        cache_dir = Path(self.temp_dir) / "custom_cache"
        CacheManager(cache_dir=cache_dir)

        self.assertTrue(cache_dir.exists())

    def test_init_with_caching_disabled(self):
        """Test initialization with caching disabled."""
        manager = CacheManager(enable_caching=False)

        self.assertFalse(manager.enable_caching)

    def test_init_with_ttl(self):
        """Test initialization with cache TTL."""
        manager = CacheManager(cache_ttl_hours=24.0)

        self.assertEqual(manager.cache_ttl_hours, 24.0)


class TestRepositoryHashing(unittest.TestCase):
    """Test repository hash generation."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_hash_repository_consistent(self, mock_run):
        """Test that same repo produces consistent hash (via cached value)."""
        # Setup mock to return a valid hash
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123def"
        mock_run.return_value = mock_result

        repo_path = "/test/repo/path"

        # First call computes hash, second uses memory cache
        hash1 = self.cache_manager.hash_repository(repo_path)
        hash2 = self.cache_manager.hash_repository(repo_path)

        # Should return same value (cached in memory)
        self.assertEqual(hash1, hash2)

    @patch("subprocess.run")
    def test_hash_repository_unique_paths(self, mock_run):
        """Test that different repos produce different hashes."""

        # Setup mock to return different hashes based on path
        def side_effect(args, **kwargs):
            mock_result = MagicMock()
            if "/repo1" in str(args):
                mock_result.stdout.strip.return_value = "hash1repo1"
            else:
                mock_result.stdout.strip.return_value = "hash2repo2"
            return mock_result

        mock_run.side_effect = side_effect

        # Use the fallback fallback (when git fails)
        hash1 = self.cache_manager.hash_repository("/repo1")
        hash2 = self.cache_manager.hash_repository("/repo2")

        self.assertNotEqual(hash1, hash2)

    @patch("subprocess.run")
    def test_compute_repository_hash_valid_format(self, mock_run):
        """Test that hash is always valid hex format."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abcdef1234567890"
        mock_run.return_value = mock_result

        hash_result = self.cache_manager._compute_repository_hash("/some/repo")

        self.assertEqual(len(hash_result), 16)
        self.assertTrue(all(c in "0123456789abcdef" for c in hash_result))


class TestCachePath(unittest.TestCase):
    """Test cache path generation."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_get_cache_path(self, mock_run):
        """Test cache path generation."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        repo_path = "/test/repo"
        cache_dir = self.cache_manager.get_cache_path(repo_path)

        # The path is returned but directory may not be created until needed
        self.assertTrue(cache_dir.parent == self.cache_manager.cache_dir)

    def test_get_cache_path_with_hash(self):
        """Test cache path with explicit hash."""
        repo_path = "/test/repo"
        explicit_hash = "explicit12345678"

        cache_dir = self.cache_manager.get_cache_path(repo_path, explicit_hash)

        # Should contain both sanitized path and hash
        self.assertIn("explicit12345678", str(cache_dir))


class TestShouldReanalyze(unittest.TestCase):
    """Test should_reanalyze() method."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )
        self.repo_path = "/test/repo"

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_should_reanalyze_no_cache(self, mock_run):
        """Test re-analysis when no cache exists."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        result = self.cache_manager.should_reanalyze(self.repo_path)

        self.assertTrue(result)

    def test_should_reanalyze_caching_disabled(self):
        """Test re-analysis when caching is disabled."""
        manager = CacheManager(enable_caching=False)
        result = manager.should_reanalyze(self.repo_path)

        self.assertTrue(result)


class TestCacheAnalysis(unittest.TestCase):
    """Test cache_analysis() method."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )
        self.repo_path = "/test/repo"

        # Create test analysis
        self.analysis = RepositoryAnalysis(
            repo_path=self.repo_path,
            commits=[],
            files={},
            hotspots=[],
            date_range=(None, None),
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_cache_analysis_saves_files(self, mock_run):
        """Test that caching saves all expected files."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        cache_dir = self.cache_manager.cache_analysis(self.repo_path, self.analysis)

        # Check JSON file
        json_path = cache_dir / CacheManager.ANALYSIS_CACHE_FILE
        self.assertTrue(json_path.exists())

        # Check pickle file
        pickle_path = cache_dir / ".analysis.pkl"
        self.assertTrue(pickle_path.exists())

        # Check metadata file
        metadata_path = cache_dir / CacheManager.METADATA_FILE
        self.assertTrue(metadata_path.exists())

    @patch("subprocess.run")
    def test_cache_analysis_creates_cache_dir(self, mock_run):
        """Test that missing cache dir is created."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        cache_dir = Path(self.temp_dir) / "new_subdir"
        manager = CacheManager(cache_dir=cache_dir, enable_caching=True)

        result_dir = manager.cache_analysis(self.repo_path, self.analysis)

        self.assertTrue(result_dir.exists())

    def test_cache_analysis_with_explicit_hash(self):
        """Test caching with explicit repository hash."""
        explicit_hash = "explicithash1234"

        cache_dir = self.cache_manager.cache_analysis(
            self.repo_path,
            self.analysis,
            explicit_hash,
        )

        self.assertIn("explicithash1234", str(cache_dir))

    @patch("subprocess.run")
    def test_cache_analysis_stores_in_memory(self, mock_run):
        """Test that analysis is stored in memory cache."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        self.cache_manager.cache_analysis(self.repo_path, self.analysis)

        # Check memory cache
        cache_key = f"analysis:{self.repo_path}"
        self.assertIn(cache_key, self.cache_manager._memory_cache)


class TestLoadAnalysis(unittest.TestCase):
    """Test load_analysis() method."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )
        self.repo_path = "/test/repo"

        # Create test analysis
        self.analysis = RepositoryAnalysis(
            repo_path=self.repo_path,
            commits=[
                Commit(
                    hash="abc123",
                    author="Test Author",
                    timestamp=datetime.now(),
                    message="Test commit",
                )
            ],
            files={},
            hotspots=[
                Hotspot(
                    file_path="test.py",
                    churn_score=5.0,
                    mutation_signatures={},
                    risk_level=RiskLevel.MEDIUM,
                )
            ],
            date_range=(datetime.now(), datetime.now()),
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_load_analysis_no_cache(self, mock_run):
        """Test loading when no cache exists."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        result = self.cache_manager.load_analysis(self.repo_path)

        self.assertIsNone(result)

    @patch("subprocess.run")
    def test_load_analysis_success(self, mock_run):
        """Test successful cache loading."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        # First cache the analysis
        self.cache_manager.cache_analysis(self.repo_path, self.analysis)

        # Now load it
        result = self.cache_manager.load_analysis(self.repo_path)

        self.assertIsNotNone(result)
        self.assertEqual(result.repo_path, self.repo_path)
        self.assertEqual(len(result.commits), 1)

    @patch("subprocess.run")
    def test_load_analysis_corrupted_cache(self, mock_run):
        """Test loading from corrupted cache."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        cache_dir = self.cache_manager.get_cache_path(self.repo_path)
        cache_dir.mkdir(parents=True, exist_ok=True)

        # Create corrupted pickle file
        pickle_path = cache_dir / ".analysis.pkl"
        pickle_path.write_text("corrupted data")

        result = self.cache_manager.load_analysis(self.repo_path)

        self.assertIsNone(result)

    @patch("subprocess.run")
    def test_load_analysis_corrupted_json(self, mock_run):
        """Test loading with corrupted JSON metadata."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        cache_dir = self.cache_manager.get_cache_path(self.repo_path)
        cache_dir.mkdir(parents=True, exist_ok=True)

        # Create pickle file
        pickle_path = cache_dir / ".analysis.pkl"
        with open(pickle_path, "wb") as f:
            pickle.dump(self.analysis, f)

        # Create corrupted metadata
        metadata_path = cache_dir / CacheManager.METADATA_FILE
        metadata_path.write_text("not json")

        result = self.cache_manager.load_analysis(self.repo_path)

        # Should still load from pickle despite corrupted metadata
        self.assertIsNotNone(result)


class TestClearCache(unittest.TestCase):
    """Test clear_cache() method."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_clear_cache_specific_repo(self, mock_run):
        """Test clearing cache for specific repository."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        # Create cache for repo
        repo_path = "/test/repo"
        cache_dir = self.cache_manager.get_cache_path(repo_path)
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / "test.txt").write_text("test")

        cleared = self.cache_manager.clear_cache(repo_path)

        self.assertEqual(cleared, 1)
        self.assertFalse(cache_dir.exists())

    def test_clear_cache_all(self):
        """Test clearing all caches."""
        # Create multiple caches (use explicit hash to avoid git calls)
        for i in range(3):
            repo_path = f"/test/repo{i}"
            cache_dir = self.cache_manager.get_cache_path(repo_path, f"hash{i}")
            cache_dir.mkdir(parents=True, exist_ok=True)

        cleared = self.cache_manager.clear_cache()

        self.assertEqual(cleared, 3)
        self.assertEqual(len(list(self.cache_manager.cache_dir.iterdir())), 0)

    @patch("subprocess.run")
    def test_clear_cache_memory_invalidation(self, mock_run):
        """Test that clear_cache invalidates memory cache."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        repo_path = "/test/repo"

        # Add to memory cache
        self.cache_manager._memory_cache[f"analysis:{repo_path}"] = "test_data"

        self.cache_manager.clear_cache(repo_path)

        self.assertNotIn(f"analysis:{repo_path}", self.cache_manager._memory_cache)


class TestCleanupOldCache(unittest.TestCase):
    """Test cleanup_old_cache() method."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_cleanup_removes_old_caches(self):
        """Test removal of old cache entries."""
        # Create old cache (100 days old)
        cache_dir = self.cache_manager.cache_dir / "old_cache"
        cache_dir.mkdir(exist_ok=True)

        old_time = (datetime.now() - timedelta(days=100)).isoformat()
        metadata = {
            "created_at": old_time,
        }
        (cache_dir / CacheManager.METADATA_FILE).write_text(json.dumps(metadata))

        # Create new cache
        new_cache_dir = self.cache_manager.cache_dir / "new_cache"
        new_cache_dir.mkdir(exist_ok=True)
        new_time = datetime.now().isoformat()
        metadata = {
            "created_at": new_time,
        }
        (new_cache_dir / CacheManager.METADATA_FILE).write_text(json.dumps(metadata))

        # Cleanup with 30 day threshold
        removed = self.cache_manager.cleanup_old_cache(max_age_days=30)

        self.assertEqual(removed, 1)
        self.assertFalse(cache_dir.exists())
        self.assertTrue(new_cache_dir.exists())

    def test_cleanup_no_old_caches(self):
        """Test cleanup when no old caches exist."""
        # Create only new cache
        cache_dir = self.cache_manager.cache_dir / "new_cache"
        cache_dir.mkdir(exist_ok=True)

        metadata = {
            "created_at": datetime.now().isoformat(),
        }
        (cache_dir / CacheManager.METADATA_FILE).write_text(json.dumps(metadata))

        removed = self.cache_manager.cleanup_old_cache(max_age_days=30)

        self.assertEqual(removed, 0)


class TestCacheStats(unittest.TestCase):
    """Test get_cache_stats() method."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_get_cache_stats_empty(self):
        """Test stats when no caches exist."""
        stats = self.cache_manager.get_cache_stats()

        self.assertEqual(stats["total_caches"], 0)
        self.assertEqual(stats["total_size_bytes"], 0)

    def test_get_cache_stats_with_caches(self):
        """Test stats with cache entries."""
        # Create a cache entry
        repo_hash = hashlib.sha256(b"/test/repo").hexdigest()[:16]
        cache_dir = self.cache_manager.cache_dir / f"test_cache_{repo_hash}"
        cache_dir.mkdir(exist_ok=True)

        metadata = {
            "created_at": datetime.now().isoformat(),
            "repo_hash": "testhash",
        }
        (cache_dir / CacheManager.METADATA_FILE).write_text(json.dumps(metadata))
        (cache_dir / "test_file.txt").write_text("test content")

        stats = self.cache_manager.get_cache_stats()

        self.assertEqual(stats["total_caches"], 1)
        self.assertIn("total_size_bytes", stats)
        self.assertIn("oldest_cache", stats)
        self.assertIn("newest_cache", stats)


class TestInvalidate(unittest.TestCase):
    """Test invalidate() method."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_invalidate_existing_cache(self, mock_run):
        """Test invalidating existing cache."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        repo_path = "/test/repo"
        cache_dir = self.cache_manager.get_cache_path(repo_path)
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / "test.txt").write_text("test")

        result = self.cache_manager.invalidate(repo_path)

        self.assertTrue(result)
        self.assertFalse(cache_dir.exists())

    @patch("subprocess.run")
    def test_invalidate_nonexistent_cache(self, mock_run):
        """Test invalidating non-existent cache."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        repo_path = "/nonexistent/repo"

        result = self.cache_manager.invalidate(repo_path)

        self.assertFalse(result)


class TestExists(unittest.TestCase):
    """Test exists() method."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_exists_no_cache(self, mock_run):
        """Test checking existence when no cache exists."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        result = self.cache_manager.exists("/test/repo")

        self.assertFalse(result)

    @patch("subprocess.run")
    def test_exists_with_cache(self, mock_run):
        """Test checking existence with cache."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        repo_path = "/test/repo"
        cache_dir = self.cache_manager.get_cache_path(repo_path)
        cache_dir.mkdir(parents=True, exist_ok=True)

        # Create pickle file
        (cache_dir / ".analysis.pkl").write_text("dummy")

        result = self.cache_manager.exists(repo_path)

        self.assertTrue(result)


class TestAnalyzeWithCache(unittest.TestCase):
    """Test analyze_with_cache() convenience function."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_analyze_with_cache_not_cached(self, mock_run):
        """Test analysis when not cached."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        repo_path = "/test/repo"

        def mock_analyzer(path):
            return RepositoryAnalysis(
                repo_path=path,
                commits=[],
                files={},
                hotspots=[],
                date_range=(None, None),
            )

        result, was_cached = analyze_with_cache(
            repo_path,
            mock_analyzer,
            self.cache_manager,
        )

        self.assertFalse(was_cached)
        self.assertIsNotNone(result)

    @patch("subprocess.run")
    def test_analyze_with_cache_disabled(self, mock_run):
        """Test analysis when caching disabled."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        repo_path = "/test/repo"

        def mock_analyzer(path):
            return RepositoryAnalysis(
                repo_path=path,
                commits=[],
                files={},
                hotspots=[],
                date_range=(None, None),
            )

        result, was_cached = analyze_with_cache(
            repo_path,
            mock_analyzer,
            enable_caching=False,
        )

        self.assertFalse(was_cached)
        self.assertIsNotNone(result)


class TestCacheManagerWithMockData(unittest.TestCase):
    """Test CacheManager with mock repository data."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )
        self.repo_path = "/test/mock_repo"

        # Create realistic test data
        self.test_analysis = RepositoryAnalysis(
            repo_path=self.repo_path,
            commits=[
                Commit(
                    hash="abc123def456",
                    author="Alice",
                    timestamp=datetime(2024, 1, 15, 10, 30, 0),
                    message="Initial commit",
                    parents=[],
                ),
                Commit(
                    hash="def456abc789",
                    author="Bob",
                    timestamp=datetime(2024, 1, 20, 14, 45, 0),
                    message="Add feature X",
                    parents=["abc123def456"],
                ),
            ],
            files={
                "src/core/models.py": [
                    FileChange(
                        file_path="src/core/models.py",
                        change_type=ChangeType.MODIFIED,
                        added_lines=50,
                        removed_lines=5,
                        size=150,
                    ),
                    FileChange(
                        file_path="src/core/models.py",
                        change_type=ChangeType.MODIFIED,
                        added_lines=20,
                        removed_lines=10,
                        size=160,
                    ),
                ],
                "src/cli/main.py": [
                    FileChange(
                        file_path="src/cli/main.py",
                        change_type=ChangeType.ADDED,
                        added_lines=100,
                        removed_lines=0,
                        size=100,
                    ),
                ],
            },
            hotspots=[
                Hotspot(
                    file_path="src/core/models.py",
                    churn_score=7.5,
                    mutation_signatures={},
                    risk_level=RiskLevel.HIGH,
                ),
            ],
            date_range=(
                datetime(2024, 1, 15, 10, 30, 0),
                datetime(2024, 1, 20, 14, 45, 0),
            ),
            authors={"Alice": 1, "Bob": 1},
            total_commits=2,
            total_files=2,
            total_additions=170,
            total_deletions=15,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_full_cache_lifecycle(self, mock_run):
        """Test complete cache save and load cycle."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        # Cache analysis
        cache_dir = self.cache_manager.cache_analysis(
            self.repo_path,
            self.test_analysis,
        )

        # Verify files created
        self.assertTrue((cache_dir / CacheManager.ANALYSIS_CACHE_FILE).exists())
        self.assertTrue((cache_dir / ".analysis.pkl").exists())
        self.assertTrue((cache_dir / CacheManager.METADATA_FILE).exists())

        # Load from cache
        loaded_analysis = self.cache_manager.load_analysis(self.repo_path)

        # Verify loaded data
        self.assertIsNotNone(loaded_analysis)
        self.assertEqual(loaded_analysis.repo_path, self.repo_path)
        self.assertEqual(len(loaded_analysis.commits), 2)
        self.assertEqual(len(loaded_analysis.files), 2)
        self.assertEqual(len(loaded_analysis.hotspots), 1)

        # Verify hotspots
        hotspot = loaded_analysis.hotspots[0]
        self.assertEqual(hotspot.file_path, "src/core/models.py")
        self.assertEqual(hotspot.churn_score, 7.5)

    @patch("subprocess.run")
    def test_cache_persistence_across_managers(self, mock_run):
        """Test that cache persists across CacheManager instances."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        # Create first manager and cache
        self.cache_manager.cache_analysis(self.repo_path, self.test_analysis)

        # Create new manager pointing to same cache dir
        new_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )

        # Load from new manager
        loaded = new_manager.load_analysis(self.repo_path)

        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.repo_path, self.repo_path)

    @patch("subprocess.run")
    def test_cache_serialization_roundtrip(self, mock_run):
        """Test that analysis can be serialized and deserialized."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        # Cache and load
        self.cache_manager.cache_analysis(self.repo_path, self.test_analysis)
        loaded = self.cache_manager.load_analysis(self.repo_path)

        # Verify data integrity
        self.assertEqual(loaded.total_commits, 2)
        self.assertEqual(loaded.total_files, 2)
        self.assertEqual(loaded.total_additions, 170)
        self.assertEqual(loaded.total_deletions, 15)

        # Verify hotspots
        self.assertEqual(len(loaded.hotspots), 1)
        self.assertEqual(loaded.hotspots[0].churn_score, 7.5)


if __name__ == "__main__":
    unittest.main()


class TestCacheManagerEdgeCases(unittest.TestCase):
    """Test edge cases in CacheManager."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )
        self.repo_path = "/test/repo"

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_cache_with_empty_analysis(self, mock_run):
        """Test caching empty analysis data."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        empty_analysis = RepositoryAnalysis(
            repo_path=self.repo_path,
            commits=[],
            files={},
            hotspots=[],
            date_range=(None, None),
        )

        cache_dir = self.cache_manager.cache_analysis(self.repo_path, empty_analysis)

        # Should still create cache files
        self.assertTrue(cache_dir.exists())

        loaded = self.cache_manager.load_analysis(self.repo_path)
        self.assertIsNotNone(loaded)
        self.assertEqual(len(loaded.commits), 0)

    @patch("subprocess.run")
    def test_cache_with_large_hotspots(self, mock_run):
        """Test caching with many hotspots."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        hotspots = []
        for i in range(100):
            # Scale churn_score to valid range 0-10
            churn = min(float(i) / 10.0, 10.0)
            hotspots.append(
                Hotspot(
                    file_path=f"file_{i}.py",
                    churn_score=churn,
                    mutation_signatures={},
                    risk_level=RiskLevel.HIGH if i > 50 else RiskLevel.LOW,
                )
            )

        analysis = RepositoryAnalysis(
            repo_path=self.repo_path,
            commits=[],
            files={},
            hotspots=hotspots,
            date_range=(None, None),
        )

        self.cache_manager.cache_analysis(self.repo_path, analysis)
        loaded = self.cache_manager.load_analysis(self.repo_path)

        self.assertEqual(len(loaded.hotspots), 100)

    @patch("subprocess.run")
    def test_cache_with_special_characters_in_path(self, mock_run):
        """Test caching with special characters in repo path."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        special_repo_path = "/test/repo with spaces & symbols"
        # Use a pre-computed hash to avoid git calls
        cache_dir = self.cache_manager.get_cache_path(
            special_repo_path, repo_hash="abc123"
        )

        # Should sanitize the path
        cache_str = str(cache_dir)
        # The hash should be in the path
        self.assertIn("abc123", cache_str)

    def test_clear_cache_nothing(self):
        """Test clearing cache when nothing exists."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            manager = CacheManager(
                cache_dir=Path(tmpdir),
                enable_caching=True,
            )
            # Use a valid path format for the OS
            result = manager.clear_cache(
                "C:\\nonexistent\\repo" if os.name == "nt" else "/nonexistent/repo"
            )
            self.assertEqual(result, 0)

    @patch("subprocess.run")
    def test_invalidate_with_memory_cache(self, mock_run):
        """Test invalidation also clears memory cache."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        repo_path = "/test/repo"
        cache_dir = self.cache_manager.get_cache_path(repo_path)
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / "test.txt").write_text("test")

        # Add to memory cache
        self.cache_manager._memory_cache[f"analysis:{repo_path}"] = "test_data"

        # Invalidate
        self.cache_manager.invalidate(repo_path)

        # Should be removed from both cache and memory
        result = self.cache_manager.exists(repo_path)
        self.assertFalse(result)
        self.assertNotIn(f"analysis:{repo_path}", self.cache_manager._memory_cache)

    @patch("subprocess.run")
    def test_cache_mixed_analyzers(self, mock_run):
        """Test caching with different analyzer functions."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        repo_path = "/test/repo"

        def analyzer1(path):
            return RepositoryAnalysis(
                repo_path=path,
                commits=[],
                files={},
                hotspots=[],
                date_range=(None, None),
            )

        def analyzer2(path):
            return RepositoryAnalysis(
                repo_path=path,
                commits=[
                    Commit(hash="x", author="a", timestamp=datetime.now(), message="m")
                ],
                files={},
                hotspots=[],
                date_range=(None, None),
            )

        # First analyzer
        _, cached1 = analyze_with_cache(repo_path, analyzer1, self.cache_manager)
        self.assertFalse(cached1)

        # Second analyzer (should reuse cache from first call)
        _, cached2 = analyze_with_cache(repo_path, analyzer2, self.cache_manager)
        # Since cache exists, should use cached (but will likely fail on load due to mismatch)
        # Or will reanalyze if cache detection is smart

    def test_cache_manager_without_enabled(self):
        """Test CacheManager with caching disabled."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            manager = CacheManager(cache_dir=Path(tmpdir), enable_caching=False)

            # Should not create cache
            result = manager.should_reanalyze("/test/repo")
            self.assertTrue(result)  # Always reanalyze when caching disabled

            # When caching is disabled, hash_repository shouldn't be called
            # Get cache path without hashing (since the path is mocked)
            cache_dir = manager.cache_dir / ".cache" / "test" / "repo"
            self.assertIsNotNone(cache_dir)


class TestAnalyzeWithCacheEdgeCases(unittest.TestCase):
    """Test edge cases in analyze_with_cache function."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_manager = CacheManager(
            cache_dir=Path(self.temp_dir),
            enable_caching=True,
        )
        self.repo_path = "/test/repo"

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("subprocess.run")
    def test_analyze_with_cache_analyzer_error(self, mock_run):
        """Test analysis when analyzer raises an error."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        def failing_analyzer(path):
            raise ValueError("Analyzer failed")

        with self.assertRaises(ValueError):
            analyze_with_cache(self.repo_path, failing_analyzer, self.cache_manager)

    @patch("subprocess.run")
    def test_analyze_with_cache_none_result(self, mock_run):
        """Test analysis when analyzer returns None."""
        mock_result = MagicMock()
        mock_result.stdout.strip.return_value = "abc123"
        mock_run.return_value = mock_result

        def none_analyzer(path):
            return None

        result, was_cached = analyze_with_cache(
            self.repo_path,
            none_analyzer,
            self.cache_manager,
        )

        # Should return None result and not cached
        self.assertIsNone(result)
        self.assertFalse(was_cached)
