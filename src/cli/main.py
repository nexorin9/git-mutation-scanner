"""
Command-line interface for Git Mutation Scanner.

A CLI tool for analyzing Git repositories using biological mutation models.
Identifies high-risk files (hotspots) and correlates them with bug introductions.
"""

import json
import os
import platform
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional, cast

import click

from analyzers.git_analyzer import GitAnalyzer
from analyzers.hotspot_detector import HotspotDetector
from config import Config, create_default_config, load_config  # type: ignore
from core.models import Hotspot, RepositoryAnalysis, RiskLevel

# Performance optimization imports
try:
    from performance import PerformanceOptimizer, StreamAnalyzer

    ORDERED_IMPORTS = True
except ImportError:
    # Graceful fallback if performance modules not available
    ORDERED_IMPORTS = False


def _check_git_installed() -> dict[str, Any]:
    """Check if Git is installed and accessible."""
    try:
        result = os.popen("git --version").read().strip()
        return {"status": "ok", "version": result, "available": True}
    except Exception as e:
        return {"status": "error", "error": str(e), "available": False}


def _check_python_env() -> dict[str, Any]:
    """Check Python environment information."""
    return {
        "status": "ok",
        "python_version": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": f"{platform.system()} {platform.release()}",
        "executable": sys.executable,
    }


def _check_project_dependencies() -> dict[str, Any]:
    """Check if required dependencies are installed."""
    dependencies = {
        "pydriller": "0.0.0",
        "pandas": "0.0.0",
        "click": "0.0.0",
        "rich": "0.0.0",
        "fastapi": "0.0.0",
        "uvicorn": "0.0.0",
    }

    for dep in dependencies:
        try:
            __import__(dep)
            dependencies[dep] = "installed"
        except ImportError:
            dependencies[dep] = "missing"

    all_installed = all(v == "installed" for v in dependencies.values())

    return {
        "status": "ok" if all_installed else "missing_dependencies",
        "dependencies": dependencies,
        "all_installed": all_installed,
    }


def _check_repository(repo_path: str) -> dict[str, Any]:
    """Check if a directory is a valid Git repository."""
    path = Path(repo_path)
    if not path.exists():
        return {"status": "error", "error": "Path does not exist", "valid": False}

    if not path.is_dir():
        return {"status": "error", "error": "Path is not a directory", "valid": False}

    git_dir = path / ".git"
    if not git_dir.exists():
        return {
            "status": "error",
            "error": "Not a Git repository (no .git directory)",
            "valid": False,
        }

    # Try to run git status
    try:
        os.popen(f'cd "{repo_path}" && git status').read()
        return {
            "status": "ok",
            "valid": True,
            "branch": _get_current_branch(repo_path),
            "ref": _get_current_ref(repo_path),
        }
    except Exception as e:
        return {"status": "error", "error": str(e), "valid": False}


def _get_current_branch(repo_path: str) -> str:
    """Get the current branch name."""
    try:
        result = (
            os.popen(f'cd "{repo_path}" && git branch --show-current').read().strip()
        )
        return result if result else "unknown"
    except Exception:
        return "unknown"


def _get_current_ref(repo_path: str) -> str:
    """Get the current commit reference."""
    try:
        result = os.popen(f'cd "{repo_path}" && git rev-parse HEAD').read().strip()
        return result if result else "unknown"
    except Exception:
        return "unknown"


def _estimate_repo_size(repo_path: str) -> dict[str, Any]:
    """Estimate repository size and statistics."""
    result: dict[str, Any] = {"status": "ok", "size": {}, "commits": 0, "files": 0}

    try:
        # Get object size
        size_output = os.popen(f'cd "{repo_path}" && du -sh .git').read()
        if size_output:
            result["size"]["git"] = (
                size_output.split()[0] if size_output.split() else "unknown"
            )

        # Count commits
        commit_count = (
            os.popen(f'cd "{repo_path}" && git rev-list --count HEAD').read().strip()
        )
        result["commits"] = int(commit_count) if commit_count.isdigit() else 0

        # Estimate file count
        file_count = (
            os.popen(f'cd "{repo_path}" && find . -type f | wc -l').read().strip()
        )
        result["files"] = int(file_count) if file_count.isdigit() else 0

        result["status"] = "ok"
    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)

    return result


class RequestContext:
    """Context for CLI request state."""

    def __init__(self) -> None:
        self.repo_path: Optional[str] = None
        self.verbose: bool = False
        self.config: Optional[Config] = None
        self.analysis: Optional[RepositoryAnalysis] = None
        self.hotspots: dict[str, Hotspot] = {}


@click.group()
@click.option(
    "--verbose/-v", "-v", is_flag=True, default=False, help="Enable verbose output"
)
@click.option(
    "--repo",
    "-r",
    "repo_path",
    type=click.Path(exists=True),
    help="Path to Git repository",
)
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=True),
    help="Path to configuration file",
)
@click.option(
    "--generate-config", is_flag=True, help="Generate default configuration file"
)
@click.option(
    "--config-out",
    "config_out",
    type=click.Path(),
    help="Output path for generated config",
)
@click.pass_context
def cli(
    ctx: click.core.Context,
    verbose: bool,
    repo_path: Optional[str],
    config_path: Optional[str],
    generate_config: bool,
    config_out: Optional[str],
) -> int:
    """Git Mutation Scanner - Analyze code changes using biological mutation models."""
    ctx.obj = RequestContext()
    ctx.obj.verbose = verbose

    # Handle config generation
    if generate_config:
        output_path = Path(config_out or "./config.yaml")
        create_default_config(str(output_path))
        click.echo(f"Default configuration created at: {output_path}")
        click.echo("Edit this file to customize scanner behavior.")
        sys.exit(0)

    # Load configuration
    try:
        ctx.obj.config = load_config(config_path)
        if verbose:
            if config_path:
                click.echo(f"[INFO] Loaded configuration from: {config_path}")
            else:
                click.echo("[INFO] Using default configuration")
    except Exception as e:
        click.echo(f"Error loading configuration: {e}", err=True)
        sys.exit(1)

    if repo_path:
        ctx.obj.repo_path = os.path.abspath(repo_path)

    return 0


@cli.command()
@click.argument("path", type=click.Path(exists=True))
@click.option(
    "--output-format",
    "-o",
    type=click.Choice(["text", "json", "html"]),
    default="text",
    help="Output format",
)
@click.option(
    "--depth", "-d", type=int, default=None, help="Maximum commits to analyze"
)
@click.option(
    "--hotspot-threshold",
    "-t",
    type=float,
    default=None,
    help="Minimum churn score for hotspots (overrides config)",
)
@click.option(
    "--full", "-f", "depth_flag", is_flag=True, help="Analyze all commits (full depth)"
)
@click.option(
    "--parallel",
    "-p",
    "use_parallel",
    is_flag=True,
    help="Use parallel processing for analysis (recommend for large repos)",
)
@click.option(
    "--stream",
    "-s",
    "use_stream",
    is_flag=True,
    help="Use streaming mode for memory efficiency (minimizes memory usage)",
)
@click.option(
    "--mode",
    "-m",
    type=click.Choice(["batch", "parallel", "stream", "incremental"]),
    default="batch",
    help="Analysis mode for optimization",
)
@click.pass_context
def scan(
    ctx: click.core.Context,
    path: str,
    output_format: str,
    depth: Optional[int],
    hotspot_threshold: Optional[float],
    depth_flag: bool,
    use_parallel: bool,
    use_stream: bool,
    mode: str,
) -> int:
    """Scan a Git repository and analyze mutation patterns."""
    ctx.obj.repo_path = os.path.abspath(path)

    repo_path = ctx.obj.repo_path
    verbose = ctx.obj.verbose
    config = ctx.obj.config

    # Determine mode and use appropriate analyzer
    analysis = None
    hotspots = {}

    # Try to use performance optimizer if available
    if ORDERED_IMPORTS and (use_parallel or use_stream or mode != "batch"):
        if verbose:
            click.echo(f"[INFO] Using {mode} analysis mode")

        # Determine depth for performance mode
        analyze_depth = None
        if depth_flag:
            analyze_depth = None
        elif depth is not None:
            analyze_depth = depth
        elif config.repository.max_depth is not None:
            analyze_depth = config.repository.max_depth

        try:
            if mode == "stream":
                # Stream mode - minimal memory usage
                if verbose:
                    click.echo("[INFO] Streaming analysis...")
                stream_result = StreamAnalyzer(repo_path).analyze_summary(
                    max_commits=analyze_depth
                )
                # Convert stream result to analysis format
                commits = stream_result.get("commits", [])
                file_changes: dict[str, list[Any]] = {}
                for fp, _data in stream_result.get("top_files_by_activity", [])[:1000]:
                    file_changes[fp] = []
                analysis = RepositoryAnalysis(
                    repo_path=repo_path,
                    commits=commits[:500] if commits else [],
                    files=file_changes,
                    hotspots=[],
                    date_range=(
                        commits[0].timestamp if commits else None,
                        commits[-1].timestamp if commits else None,
                    ),
                    authors={
                        a: stream_result.get("total_commits", 0)
                        for a in stream_result.get("author_activity", [])[:50]
                    },
                    total_commits=stream_result.get("total_commits", 0),
                    total_files=stream_result.get("total_files", 0),
                    total_additions=0,
                    total_deletions=0,
                )
                # Build simple hotspots from top active files
                for fp, _, adds, mods, dels in stream_result.get(
                    "top_files_by_activity", []
                )[:50]:
                    churn = adds + mods + dels
                    hotspots[fp] = Hotspot(
                        file_path=fp,
                        churn_score=min(10.0, churn * 0.5),
                        mutation_signatures={},
                        risk_level=RiskLevel.HIGH
                        if churn > 10
                        else (RiskLevel.MEDIUM if churn > 3 else RiskLevel.LOW),
                    )
            else:
                # Parallel or batch mode with PerformanceOptimizer
                optimizer = PerformanceOptimizer(
                    repo_path,
                    config={
                        "batch_size": 100,
                        "max_workers": 4 if mode == "parallel" else 2,
                        "use_threads": mode != "parallel",
                        "enable_incremental": mode == "incremental",
                    },
                )
                analysis = optimizer.analyze(
                    max_commits=analyze_depth,
                    collect_hotspots=True,
                )
                hotspots = {h.file_path: h for h in analysis.hotspots}

        except Exception as e:
            if verbose:
                click.echo(
                    f"[WARN] Performance mode failed, falling back to standard: {e}"
                )
            # Fall back to standard analysis
            pass

    # Fallback to standard analysis if needed
    if analysis is None:
        # Apply命令行参数覆盖
        if hotspot_threshold is not None:
            config.hotspot.min_churn_threshold = hotspot_threshold

        if verbose:
            click.echo(f"[INFO] Scanning repository: {repo_path}")
            click.echo(f"[INFO] Depth: {'full' if depth_flag else (depth or 'all')}")
            click.echo(
                f"[INFO] Hotspot threshold: {config.hotspot.min_churn_threshold}"
            )

        # Determine depth from config or command line
        analyze_depth = None
        if depth_flag:
            analyze_depth = None
        elif depth is not None:
            analyze_depth = depth
        elif config.repository.max_depth is not None:
            analyze_depth = config.repository.max_depth

        # Initialize analyzer
        analyzer = GitAnalyzer(repo_path, depth=analyze_depth)

        if verbose:
            click.echo("[INFO] Collecting commits...")

        commits = analyzer.collect_commits()
        if verbose:
            click.echo(f"[INFO] Collected {len(commits)} commits")

        if verbose:
            click.echo("[INFO] Collecting file changes...")

        file_changes = analyzer.collect_file_changes()
        if verbose:
            click.echo(f"[INFO] Found {len(file_changes)} files with changes")

        # Detect hotspots
        if verbose:
            click.echo("[INFO] Detecting hotspots...")

        detector = HotspotDetector()
        detector.set_file_changes(file_changes)
        hotspots = detector.detect_hotspots()

        # Build analysis object for standard mode
        # Get date range from commits
        date_range: tuple[Optional[datetime], Optional[datetime]] = (None, None)
        if commits:
            date_range = (commits[0].timestamp, commits[-1].timestamp)

        analysis = RepositoryAnalysis(
            repo_path=repo_path,
            commits=commits,
            files=file_changes,
            hotspots=[],
            date_range=date_range,
            authors={},
            total_commits=len(commits) if commits else 0,
            total_files=len(file_changes),
            total_additions=0,
            total_deletions=0,
        )
        ctx.obj.analysis = analysis
        ctx.obj.hotspots = hotspots

        # Output results
        if output_format == "json":
            _output_json(analysis, hotspots)
        elif output_format == "html":
            _output_html(analysis, hotspots)
        else:
            _output_text(analysis, hotspots)

        return 0
    else:
        # Already analyzed with performance mode
        filtered_hotspots = hotspots
        ctx.obj.analysis = analysis
        ctx.obj.hotspots = filtered_hotspots

        if verbose:
            click.echo(f"[INFO] Found {len(hotspots)} total hotspots")

        # Output results
        if output_format == "json":
            _output_json(analysis, filtered_hotspots)
        elif output_format == "html":
            _output_html(analysis, filtered_hotspots)
        else:
            _output_text(analysis, filtered_hotspots)

        return 0


@cli.command()
@click.option(
    "--repo",
    "-r",
    "repo_path",
    type=click.Path(exists=True),
    required=True,
    help="Path to Git repository",
)
@click.option(
    "--output-format",
    "-o",
    type=click.Choice(["text", "json", "html"]),
    default="text",
    help="Output format",
)
@click.option(
    "--depth", "-d", type=int, default=None, help="Maximum commits to analyze"
)
@click.option(
    "--full", "-f", "depth_flag", is_flag=True, help="Analyze all commits (full depth)"
)
@click.option(
    "--parallel",
    "-p",
    "use_parallel",
    is_flag=True,
    help="Use parallel processing for analysis",
)
@click.option(
    "--stream",
    "-s",
    "use_stream",
    is_flag=True,
    help="Use streaming mode for memory efficiency",
)
@click.option(
    "--mode",
    "-m",
    type=click.Choice(["batch", "parallel", "stream", "incremental"]),
    default="batch",
    help="Analysis mode for optimization",
)
@click.pass_context
def analyze(
    ctx: click.core.Context,
    repo_path: str,
    output_format: str,
    depth: Optional[int],
    depth_flag: bool,
    use_parallel: bool,
    use_stream: bool,
    mode: str,
) -> int:
    """Analyze a Git repository (alias for scan command)."""
    # Delegate to scan command logic
    ctx.obj.repo_path = os.path.abspath(repo_path)
    result: Optional[int] = cast(
        Optional[int],
        scan.callback(  # type: ignore[misc]
            ctx=ctx,
            path=repo_path,
            output_format=output_format,
            depth=depth,
            hotspot_threshold=None,
            depth_flag=depth_flag,
            use_parallel=use_parallel,
            use_stream=use_stream,
            mode=mode,
        ),
    )
    return result if result is not None else 0


@cli.command()
@click.pass_context
def report(ctx: click.core.Context) -> int:
    """Generate a detailed analysis report."""
    analysis = ctx.obj.analysis
    hotspots = ctx.obj.hotspots

    if not analysis:
        click.echo("Error: No analysis data. Run 'scan' or 'analyze' first.", err=True)
        return 1

    # Generate report
    report_lines = [
        "=" * 60,
        "GIT MUTATION SCAN REPORT",
        "=" * 60,
        "",
        f"Repository: {analysis.repo_path}",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "-" * 40,
        "SUMMARY",
        "-" * 40,
        f"Total Commits: {analysis.total_commits}",
        f"Total Files: {analysis.total_files}",
        f"Total Additions: {analysis.total_additions}",
        f"Total Deletions: {analysis.total_deletions}",
        f"Date Range: {analysis.start_date.strftime('%Y-%m-%d') if analysis.start_date else 'N/A'} - "
        f"{analysis.end_date.strftime('%Y-%m-%d') if analysis.end_date else 'N/A'}",
        f"Number of Authors: {len(analysis.authors)}",
        "",
        "-" * 40,
        "HOTSPOTS",
        "-" * 40,
    ]

    if hotspots:
        # Sort by churn score descending
        sorted_hotspots = sorted(
            hotspots.values(), key=lambda h: h.churn_score, reverse=True
        )
        for hs in sorted_hotspots:
            report_lines.extend(
                [
                    f"\nFile: {hs.file_path}",
                    f"  Churn Score: {hs.churn_score:.3f}",
                    f"  Risk Level: {hs.risk_level.value.upper()}",
                    f"  Total Commits: {hs.total_commits}",
                    f"  Recent Commits (90d): {hs.recent_commits}",
                    f"  Author Entropy: {hs.author_entropy:.3f}",
                    f"  Time Entropy: {hs.time_entropy:.3f}",
                ]
            )

            if hs.mutation_signatures:
                report_lines.append("  Mutation Signatures:")
                for mut_type, freq in hs.mutation_signatures.items():
                    report_lines.append(f"    - {mut_type.value}: {freq:.1%}")
    else:
        report_lines.append("No hotspots detected.")

    report_lines.extend(
        [
            "",
            "-" * 40,
            "AUTHORS",
            "-" * 40,
        ]
    )

    for author, count in sorted(
        analysis.authors.items(), key=lambda x: x[1], reverse=True
    ):
        report_lines.append(f"  {author}: {count} commits")

    report_lines.append("")
    report_lines.append("=" * 60)
    report_lines.append("END OF REPORT")
    report_lines.append("=" * 60)

    click.echo("\n".join(report_lines))
    return 0


def _output_text(analysis: RepositoryAnalysis, hotspots: dict[str, Hotspot]) -> None:
    """Output results in human-readable text format."""
    click.echo("")
    click.echo("=" * 60)
    click.echo("GIT MUTATION SCAN RESULTS")
    click.echo("=" * 60)
    click.echo("")
    click.echo(f"Repository: {analysis.repo_path}")
    click.echo(f"Commits analyzed: {analysis.total_commits}")
    click.echo(f"Files changed: {analysis.total_files}")
    click.echo(f"Total additions: {analysis.total_additions}")
    click.echo(f"Total deletions: {analysis.total_deletions}")

    # Hotspots summary
    click.echo("")
    click.echo("-" * 40)
    click.echo(f"HOTSPOTS ({len(hotspots)} found)")
    click.echo("-" * 40)

    if hotspots:
        sorted_hotspots = sorted(
            hotspots.values(), key=lambda h: h.churn_score, reverse=True
        )
        for hs in sorted_hotspots:
            color = _get_risk_color(hs.risk_level)
            click.echo(click.style(f"  {hs.file_path}", fg=color, bold=True))
            click.echo(f"    Churn Score: {hs.churn_score:.3f}")
            click.echo(f"    Risk Level: {hs.risk_level.value.upper()}")
            click.echo(f"    Commits: {hs.total_commits} (recent: {hs.recent_commits})")
            click.echo("")
    else:
        click.echo("  No hotspots detected (try lowering the threshold)")


def _output_json(analysis: RepositoryAnalysis, hotspots: dict[str, Hotspot]) -> None:
    """Output results as JSON."""
    result = {
        "repo_path": analysis.repo_path,
        "timestamp": datetime.now().isoformat(),
        "summary": {
            "total_commits": analysis.total_commits,
            "total_files": analysis.total_files,
            "total_additions": analysis.total_additions,
            "total_deletions": analysis.total_deletions,
        },
        "date_range": {
            "start": analysis.start_date.isoformat() if analysis.start_date else None,
            "end": analysis.end_date.isoformat() if analysis.end_date else None,
        },
        "authors": analysis.authors,
        "hotspots": {fp: hs.to_dict() for fp, hs in hotspots.items()},
    }
    click.echo(json.dumps(result, indent=2))


def _output_html(analysis: RepositoryAnalysis, hotspots: dict[str, Hotspot]) -> None:
    """Output results as HTML."""
    html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Git Mutation Scan Report</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 40px; }}
        h1 {{ color: #333; }}
        .summary {{ background: #f5f5f5; padding: 20px; border-radius: 8px; }}
        .hotspot {{ border: 1px solid #ddd; padding: 15px; margin: 10px 0; border-radius: 4px; }}
        .hotspot.critical {{ border-color: #f44336; }}
        .hotspot.high {{ border-color: #ff9800; }}
        .hotspot.medium {{ border-color: #ffc107; }}
        .hotspot.low {{ border-color: #4caf50; }}
        .risk-level {{ font-weight: bold; text-transform: uppercase; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background: #f5f5f5; }}
    </style>
</head>
<body>
    <h1>Git Mutation Scan Report</h1>
    <p>Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>

    <div class="summary">
        <h2>Summary</h2>
        <table>
            <tr><th>Metric</th><th>Value</th></tr>
            <tr><td>Repository</td><td>{analysis.repo_path}</td></tr>
            <tr><td>Total Commits</td><td>{analysis.total_commits}</td></tr>
            <tr><td>Total Files</td><td>{analysis.total_files}</td></tr>
            <tr><td>Additions</td><td>{analysis.total_additions}</td></tr>
            <tr><td>Deletions</td><td>{analysis.total_deletions}</td></tr>
        </table>
    </div>

    <h2>Hotspots ({len(hotspots)} found)</h2>"""

    if hotspots:
        sorted_hotspots = sorted(
            hotspots.values(), key=lambda h: h.churn_score, reverse=True
        )
        for hs in sorted_hotspots:
            html += f"""
    <div class="hotspot {hs.risk_level.value}">
        <h3>{hs.file_path}</h3>
        <p><span class="risk-level" style="color: {_get_risk_color(hs.risk_level, hex=True)}">{hs.risk_level.value.upper()}</span></p>
        <p><strong>Churn Score:</strong> {hs.churn_score:.3f}</p>
        <p><strong>Commits:</strong> {hs.total_commits} (recent: {hs.recent_commits})</p>
        <p><strong>Author Entropy:</strong> {hs.author_entropy:.3f}</p>
        <p><strong>Time Entropy:</strong> {hs.time_entropy:.3f}</p>
    </div>"""
    else:
        html += "<p>No hotspots detected.</p>"

    html += """
</body>
</html>"""
    click.echo(html)


def _get_risk_color(risk_level: RiskLevel, hex: bool = False) -> str:
    """Get color for risk level."""
    colors = {
        RiskLevel.CRITICAL: ("red", "#f44336"),
        RiskLevel.HIGH: ("yellow", "#ff9800"),
        RiskLevel.MEDIUM: ("blue", "#2196f3"),
        RiskLevel.LOW: ("green", "#4caf50"),
        RiskLevel.UNKNOWN: ("white", "#999999"),
    }
    return colors.get(risk_level, colors[RiskLevel.UNKNOWN])[1 if hex else 0]


@cli.command()
@click.option(
    "--repo",
    "-r",
    "repo_path",
    type=click.Path(exists=True),
    help="Path to Git repository to diagnose (optional)",
)
@click.option(
    "--full",
    "-f",
    is_flag=True,
    help="Run full diagnostic including repository analysis",
)
@click.option(
    "--output",
    "-o",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format",
)
@click.pass_context
def diagnose(
    ctx: click.core.Context,
    repo_path: Optional[str],
    full: bool,
    output: str,
) -> int:
    """Diagnose system environment and Git repository issues.

    This command checks:
    - Git installation and version
    - Python environment
    - Required dependencies
    - Repository validity (if path provided)

    Examples:
      # Basic system diagnostic
      mutation-scanner diagnose

      # Diagnose a specific repository
      mutation-scanner diagnose --repo /path/to/repo

      # Full diagnostic with repository analysis
      mutation-scanner diagnose --repo /path/to/repo --full

      # Output as JSON
      mutation-scanner diagnose --output json
    """
    ctx.obj = RequestContext()
    verbose = ctx.obj.verbose

    # Start diagnostic
    diagnostic: dict[str, Any] = {
        "timestamp": datetime.now().isoformat(),
        "system": {},
        "git": {},
        "python": {},
        "dependencies": {},
        "repository": {},
        "recommendations": list[str](),
    }

    # Check Git installation
    if verbose:
        click.echo("[INFO] Checking Git installation...")
    git_check = _check_git_installed()
    diagnostic["git"] = git_check
    if git_check.get("status") != "ok":
        diagnostic["recommendations"].append(
            "Install Git and ensure it's in your PATH. https://git-scm.com/"
        )

    # Check Python environment
    if verbose:
        click.echo("[INFO] Checking Python environment...")
    python_check = _check_python_env()
    diagnostic["python"] = python_check

    # Check dependencies
    if verbose:
        click.echo("[INFO] Checking dependencies...")
    deps_check = _check_project_dependencies()
    diagnostic["dependencies"] = deps_check
    if not deps_check.get("all_installed", True):
        missing = [
            k for k, v in deps_check.get("dependencies", {}).items() if v == "missing"
        ]
        diagnostic["recommendations"].append(
            f"Install missing dependencies: pip install {' '.join(missing)}"
        )

    # Check repository if provided
    if repo_path:
        if verbose:
            click.echo(f"[INFO] Checking repository: {repo_path}")
        repo_check = _check_repository(repo_path)
        diagnostic["repository"] = repo_check

        if repo_check.get("valid"):
            # Run full repository diagnostics if requested
            if full:
                if verbose:
                    click.echo("[INFO] Running full repository analysis...")
                size_info = _estimate_repo_size(repo_path)
                diagnostic["repository"]["size"] = size_info

    # Generate recommendations based on failures
    if diagnostic["git"].get("status") != "ok":
        diagnostic["recommendations"].append(
            "Install Git and ensure it's in your PATH. https://git-scm.com/"
        )

    if not diagnostic["dependencies"].get("all_installed", True):
        missing = [
            k
            for k, v in diagnostic["dependencies"].get("dependencies", {}).items()
            if v == "missing"
        ]
        diagnostic["recommendations"].append(
            f"Install missing dependencies: pip install {' '.join(missing)}"
        )

    # Check for .git directory if repo path given but not valid
    if repo_path and not diagnostic["repository"].get("valid"):
        git_dir = Path(repo_path) / ".git"
        if not git_dir.exists():
            diagnostic["recommendations"].append(
                f"Initialize Git repository: cd {repo_path} && git init"
            )

    # Output results
    diagnostic["recommendations_count"] = len(diagnostic["recommendations"])

    if output == "json":
        click.echo(json.dumps(diagnostic, indent=2, ensure_ascii=False))
    else:
        _output_diagnostic_text(diagnostic)

    # Exit with error if critical issues found
    critical_issues = len([r for r in diagnostic["recommendations"] if "Git" in r])
    if critical_issues > 0:
        return 1

    return 0


def _output_diagnostic_text(diagnostic: dict[str, Any]) -> None:
    """Output diagnostic results in human-readable text format."""
    click.echo("")
    click.echo("=" * 60)
    click.echo("GIT MUTATION SCANNER DIAGNOSTIC REPORT")
    click.echo("=" * 60)
    click.echo("")
    click.echo(f"Timestamp: {diagnostic.get('timestamp', 'N/A')}")

    # Git Status
    click.echo("")
    click.echo("-" * 40)
    click.echo("GIT INSTALLATION")
    click.echo("-" * 40)
    git = diagnostic.get("git", {})
    if git.get("status") == "ok":
        click.echo(click.style("  Status: OK", fg="green"))
        click.echo(f"  Version: {git.get('version', 'N/A')}")
    else:
        click.echo(
            click.style(f"  Status: ERROR - {git.get('error', 'Unknown')}", fg="red")
        )

    # Python Environment
    click.echo("")
    click.echo("-" * 40)
    click.echo("PYTHON ENVIRONMENT")
    click.echo("-" * 40)
    python = diagnostic.get("python", {})
    click.echo(f"  Python Version: {python.get('python_version', 'N/A')}")
    click.echo(f"  Implementation: {python.get('implementation', 'N/A')}")
    click.echo(f"  Platform: {python.get('platform', 'N/A')}")

    # Dependencies
    click.echo("")
    click.echo("-" * 40)
    click.echo("DEPENDENCIES")
    click.echo("-" * 40)
    deps = diagnostic.get("dependencies", {})
    deps_status = deps.get("all_installed", False)
    status_color = "green" if deps_status else "red"
    status_text = "All installed" if deps_status else "Some missing"
    click.echo(click.style(f"  Status: {status_text}", fg=status_color))

    for dep, status in deps.get("dependencies", {}).items():
        dep_color = "green" if status == "installed" else "red"
        click.echo(click.style(f"    {dep}: {status}", fg=dep_color))

    # Repository Status
    click.echo("")
    click.echo("-" * 40)
    click.echo("REPOSITORY")
    click.echo("-" * 40)
    repo = diagnostic.get("repository", {})
    if repo:
        if repo.get("valid"):
            click.echo(click.style("  Status: OK", fg="green"))
            click.echo(f"  Branch: {repo.get('branch', 'N/A')}")
            click.echo(f"  Current Commit: {repo.get('ref', 'N/A')}")
            size = repo.get("size", {})
            if size:
                click.echo(f"  Git Size: {size.get('git', 'N/A')}")
                click.echo(f"  Total Commits: {size.get('commits', 0)}")
                click.echo(f"  Estimated Files: {size.get('files', 0)}")
        else:
            click.echo(click.style("  Status: INVALID", fg="red"))
            click.echo(f"  Error: {repo.get('error', 'Unknown')}")
    else:
        click.echo("  No repository specified (use --repo to check)")

    # Recommendations
    click.echo("")
    click.echo("-" * 40)
    click.echo(f"RECOMMENDATIONS ({len(diagnostic.get('recommendations', []))})")
    click.echo("-" * 40)

    recommendations = diagnostic.get("recommendations", [])
    if recommendations:
        for i, rec in enumerate(recommendations, 1):
            click.echo(f"  {i}. {rec}")
    else:
        click.echo(click.style("  No issues found!", fg="green"))

    click.echo("")
    click.echo("=" * 60)
    click.echo("END OF DIAGNOSTIC")
    click.echo("=" * 60)


# Entry point for package execution
def main() -> int:
    """Main entry point for CLI."""
    try:
        return cli() or 0
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
