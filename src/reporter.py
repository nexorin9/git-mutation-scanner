"""
Result reporter module for Git Mutation Scanner.

Generates human-readable reports from Git repository analysis results.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

# Use type: ignore for optional markdown dependency
try:
    import markdown  # type: ignore[import-untyped]
except ImportError:
    markdown = None  # type: ignore

from core.models import MutationType, RepositoryAnalysis, RiskLevel


class ReportGenerator:
    """
    Generates reports from repository analysis results.

    Provides multiple output formats: text, JSON, Markdown, and HTML.
    Includes summary statistics, hotspot details, and mutation spectrum visualization.
    """

    def __init__(self, analysis: RepositoryAnalysis):
        """
        Initialize the report generator with analysis data.

        Args:
            analysis: RepositoryAnalysis containing theGit scan results
        """
        self.analysis = analysis

    def generate_summary(self) -> dict[str, Any]:
        """
        Generate a statistical summary of the repository analysis.

        Returns:
            Dictionary containing summary statistics including:
            - total_commits, total_files, total_additions, total_deletions
            - date range
            - author statistics
            - hotspot statistics
        """
        # Calculate hotspot statistics by risk level
        risk_counts = {level.value: 0 for level in RiskLevel}
        for hs in self.analysis.hotspots:
            risk_counts[hs.risk_level.value] += 1

        # Calculate(mutations by type
        mutation_totals = {mt.value: 0 for mt in MutationType}
        for hs in self.analysis.hotspots:
            for mut_type, freq in hs.mutation_signatures.items():
                mutation_totals[mut_type.value] += int(freq * 100)

        summary = {
            "repository": {
                "path": self.analysis.repo_path,
                "total_commits": self.analysis.total_commits,
                "total_files": self.analysis.total_files,
                "total_additions": self.analysis.total_additions,
                "total_deletions": self.analysis.total_deletions,
            },
            "date_range": {
                "start": self.analysis.start_date.isoformat()
                if self.analysis.start_date
                else None,
                "end": self.analysis.end_date.isoformat()
                if self.analysis.end_date
                else None,
            },
            "authors": {
                "count": len(self.analysis.authors),
                "commits_per_author": dict(self.analysis.authors),
            },
            "hotspots": {
                "total": len(self.analysis.hotspots),
                "by_risk_level": risk_counts,
            },
            "mutation_spectrum": {
                "totals": mutation_totals,
                "total_mutation_points": sum(mutation_totals.values()),
            },
            "generated_at": datetime.now().isoformat(),
        }

        return summary

    def generate_hotspot_report(self) -> list[dict[str, Any]]:
        """
        Generate a detailed report of all detected hotspots.

        Returns:
            List of hotspot dictionaries, each containing:
            - file_path, churn_score, risk_level
            - mutation signatures
            - entropy metrics
            - commit history
        """
        # Sort hotspots by churn score descending
        sorted_hotspots = sorted(
            self.analysis.hotspots, key=lambda h: h.churn_score, reverse=True
        )

        report = []
        for hs in sorted_hotspots:
            hotspot_info = {
                "file_path": hs.file_path,
                "churn_score": round(hs.churn_score, 3),
                "risk_level": hs.risk_level.value.upper(),
                "risk_level_enum": hs.risk_level.value,
                "total_commits": hs.total_commits,
                "recent_commits_90d": hs.recent_commits,
                "author_entropy": round(hs.author_entropy, 3),
                "time_entropy": round(hs.time_entropy, 3),
                "first_commit": hs.first_commit.isoformat()
                if hs.first_commit
                else None,
                "last_commit": hs.last_commit.isoformat() if hs.last_commit else None,
                "mutation_signatures": {
                    mut_type.value: round(freq, 3)
                    for mut_type, freq in hs.mutation_signatures.items()
                },
            }
            report.append(hotspot_info)

        return report

    def generate_mutation_spectrum(self) -> dict[str, Any]:
        """
        Generate mutation spectrum data for visualization.

        Aggregates mutation types across all files and calculates
        frequency distributions.

        Returns:
            Dictionary containing:
            - spectrum: mutation type frequencies
            - distribution: categorized counts (low/medium/high)
            - top_mutated_files: files with highest mutation counts
        """
        # Handle empty hotspots case
        if not self.analysis.hotspots:
            return {
                "spectrum": {},
                "distribution": {"low": 0, "medium": 0, "high": 0},
                "top_mutated_files": [],
                "total_files_analyzed": 0,
            }

        # Aggregate mutation frequencies across all hotspots
        spectrum = {mt.value: 0.0 for mt in MutationType}
        file_mutation_counts: dict[str, int] = {}

        for hs in self.analysis.hotspots:
            # Sum mutation signatures
            for mut_type, freq in hs.mutation_signatures.items():
                spectrum[mut_type.value] += freq

            # Track per-file mutation counts
            total_mutation = sum(hs.mutation_signatures.values())
            if total_mutation > 0:
                file_mutation_counts[hs.file_path] = int(total_mutation * 100)

        # Normalize spectrum to percentages
        total = sum(spectrum.values())
        if total > 0:
            spectrum = {k: round(v / total * 100, 1) for k, v in spectrum.items()}

        # Categorize files by mutation count
        distribution = {"low": 0, "medium": 0, "high": 0}
        for _path, count in file_mutation_counts.items():
            if count < 10:
                distribution["low"] += 1
            elif count < 50:
                distribution["medium"] += 1
            else:
                distribution["high"] += 1

        # Get top 10 most mutated files
        sorted_files = sorted(
            file_mutation_counts.items(), key=lambda x: x[1], reverse=True
        )[:10]

        return {
            "spectrum": spectrum,
            "distribution": distribution,
            "top_mutated_files": sorted_files,
            "total_files_analyzed": len(self.analysis.hotspots),
        }

    def export_to_json(self, output_path: Optional[str] = None) -> str:
        """
        Export analysis results to JSON format.

        Args:
            output_path: Optional path to write JSON file. If None, returns JSON string.

        Returns:
            JSON string or path to written file
        """
        report = {
            "summary": self.generate_summary(),
            "hotspots": self.generate_hotspot_report(),
            "mutation_spectrum": self.generate_mutation_spectrum(),
        }

        json_str = json.dumps(report, indent=2, ensure_ascii=False)

        if output_path:
            Path(output_path).write_text(json_str, encoding="utf-8")
            return output_path

        return json_str

    def export_to_markdown(self) -> str:
        """
        Export analysis results to Markdown format.

        Returns:
            Markdown string with formatted report
        """
        lines = []

        # Header
        lines.append("# Git Mutation Scan Report")
        lines.append("")
        lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"**Repository:** `{self.analysis.repo_path}`")
        lines.append("")

        # Summary section
        lines.append("## Summary")
        lines.append("")
        lines.append("| Metric | Value |")
        lines.append("|--------|-------|")
        lines.append(f"| Total Commits | {self.analysis.total_commits} |")
        lines.append(f"| Total Files | {self.analysis.total_files} |")
        lines.append(f"| Total Additions | {self.analysis.total_additions} |")
        lines.append(f"| Total Deletions | {self.analysis.total_deletions} |")
        lines.append(f"| Date Range | {self._format_date_range()} |")
        lines.append(f"| Number of Authors | {len(self.analysis.authors)} |")
        lines.append("")

        # Hotspots section
        lines.append("## Hotspots")
        lines.append("")

        if self.analysis.hotspots:
            # Risk level emoji mapping
            risk_emoji = {
                RiskLevel.CRITICAL: "🔥",
                RiskLevel.HIGH: "⚠️",
                RiskLevel.MEDIUM: "🟡",
                RiskLevel.LOW: "🟢",
                RiskLevel.UNKNOWN: "⚪",
            }

            sorted_hotspots = sorted(
                self.analysis.hotspots, key=lambda h: h.churn_score, reverse=True
            )

            lines.append("| File | Churn Score | Risk | Commits | Recent |")
            lines.append("|------|-------------|------|---------|--------|")

            for hs in sorted_hotspots:
                emoji = risk_emoji.get(hs.risk_level, "⚪")
                lines.append(
                    f"| `{hs.file_path}` | {hs.churn_score:.3f} | "
                    f"{emoji} {hs.risk_level.value.upper()} | "
                    f"{hs.total_commits} | {hs.recent_commits} |"
                )

            lines.append("")
        else:
            lines.append("*No hotspots detected.*")
            lines.append("")

        # Mutation Spectrum section
        lines.append("## Mutation Spectrum")
        lines.append("")

        spectrum = self.generate_mutation_spectrum()
        lines.append("### By Type")
        lines.append("")

        if spectrum["spectrum"]:
            lines.append("| Mutation Type | Frequency |")
            lines.append("|---------------|-----------|")
            for mut_type, freq in spectrum["spectrum"].items():
                lines.append(f"| {mut_type} | {freq:.1%} |")
            lines.append("")
        else:
            lines.append("*No mutation data available.*")
            lines.append("")

        # Authors section
        lines.append("## Authors")
        lines.append("")

        if self.analysis.authors:
            lines.append("| Author | Commits |")
            lines.append("|--------|---------|")
            sorted_authors = sorted(
                self.analysis.authors.items(), key=lambda x: x[1], reverse=True
            )
            for author, count in sorted_authors:
                lines.append(f"| {author} | {count} |")
            lines.append("")
        else:
            lines.append("*No author data available.*")
            lines.append("")

        # Footer
        lines.append("---")
        lines.append("*Report generated by Git Mutation Scanner*")

        return "\n".join(lines)

    def export_to_html(self, output_path: Optional[str] = None) -> str:
        """
        Export analysis results to HTML format.

        Args:
            output_path: Optional path to write HTML file. If None, returns HTML string.

        Returns:
            HTML string or path to written file
        """
        # Generate report data
        self.generate_summary()
        hotspots = self.generate_hotspot_report()
        spectrum = self.generate_mutation_spectrum()

        # Build hotspots table rows
        hotspot_rows = ""
        if hotspots:
            for hs in hotspots:
                risk_class = hs["risk_level_enum"].lower()
                hotspot_rows += f"""        <div class="hotspot {risk_class}">
          <h3>{self._escape_html(hs["file_path"])}</h3>
          <div class="hotspot-meta">
            <span class="risk-badge {risk_class}">{hs["risk_level"]}</span>
            <span class="churn-score">Churn: {hs["churn_score"]:.3f}</span>
          </div>
          <div class="hotspot-details">
            <p><strong>Commits:</strong> {hs["total_commits"]} (recent: {hs["recent_commits_90d"]})</p>
            <p><strong>Author Entropy:</strong> {hs["author_entropy"]:.3f}</p>
            <p><strong>Time Entropy:</strong> {hs["time_entropy"]:.3f}</p>
          </div>"""
                if hs["mutation_signatures"]:
                    hotspot_rows += """          <div class="mutation-sigs">
            <h4>Mutation Signatures:</h4>
            <ul>"""
                    for mut_type, freq in hs["mutation_signatures"].items():
                        hotspot_rows += f"""              <li><span class="mut-type">{mut_type}</span>: {freq:.1%}</li>"""
                    hotspot_rows += """            </ul>
          </div>"""
                hotspot_rows += """
        </div>"""

        # Build mutation spectrum bars
        mutation_bars = ""
        if spectrum["spectrum"]:
            for mut_type, freq in spectrum["spectrum"].items():
                bar_width = max(freq * 100, 1)
                mutation_bars += f"""        <div class="mutation-bar">
          <span class="mut-label">{mut_type}</span>
          <div class="mut-bar-container">
            <div class="mut-bar-fill" style="width: {bar_width}%"></div>
          </div>
          <span class="mut-percent">{freq:.1f}%</span>
        </div>"""

        # Build authors list
        authors_list = ""
        if self.analysis.authors:
            sorted_authors = sorted(
                self.analysis.authors.items(), key=lambda x: x[1], reverse=True
            )
            authors_list = '        <ul class="author-list">'
            for author, count in sorted_authors:
                authors_list += f"""          <li><span class="author-name">{author}</span><span class="author-count">{count} commits</span></li>"""
            authors_list += "        </ul>"

        html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Git Mutation Scan Report</title>
    <style>
        :root {{
            --critical-color: #f44336;
            --high-color: #ff9800;
            --medium-color: #ffc107;
            --low-color: #4caf50;
            --unknown-color: #9e9e9e;
            --bg-color: #f5f7fa;
            --card-bg: #ffffff;
            --text-primary: #2c3e50;
            --text-secondary: #7f8c8d;
        }}

        * {{
            box-sizing: border-box;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background: var(--bg-color);
            color: var(--text-primary);
            line-height: 1.6;
        }}

        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}

        h1 {{
            color: var(--text-primary);
            border-bottom: 2px solid #e1e4e8;
            padding-bottom: 10px;
            margin-bottom: 20px;
        }}

        h2 {{
            color: var(--text-primary);
            font-size: 1.4em;
            margin-top: 30px;
            margin-bottom: 15px;
            border-bottom: 1px solid #e1e4e8;
            padding-bottom: 8px;
        }}

        h3 {{
            color: var(--text-primary);
            font-size: 1.1em;
            margin: 10px 0;
        }}

        .metadata {{
            background: var(--card-bg);
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}

        .metadata p {{
            margin: 5px 0;
            color: var(--text-secondary);
        }}

        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
            margin-top: 15px;
        }}

        .stat-card {{
            background: var(--card-bg);
            padding: 15px;
            border-radius: 8px;
            text-align: center;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}

        .stat-card .value {{
            font-size: 2em;
            font-weight: bold;
            color: var(--text-primary);
        }}

        .stat-card .label {{
            color: var(--text-secondary);
            font-size: 0.85em;
            margin-top: 5px;
        }}

        .hotspot {{
            background: var(--card-bg);
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 15px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}

        .hotspot.critical {{
            border-left: 4px solid var(--critical-color);
        }}

        .hotspot.high {{
            border-left: 4px solid var(--high-color);
        }}

        .hotspot.medium {{
            border-left: 4px solid var(--medium-color);
        }}

        .hotspot.low {{
            border-left: 4px solid var(--low-color);
        }}

        .hotspot .hotspot-meta {{
            display: flex;
            align-items: center;
            gap: 15px;
            margin-bottom: 10px;
            flex-wrap: wrap;
        }}

        .hotspot .hotspot-details p {{
            margin: 5px 0;
            color: var(--text-secondary);
            font-size: 0.9em;
        }}

        .hotspot .mutation-sigs {{
            margin-top: 15px;
            padding-top: 15px;
            border-top: 1px solid #e1e4e8;
        }}

        .hotspot .mutation-sigs ul {{
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            list-style: none;
            padding: 0;
            margin: 0;
        }}

        .hotspot .mutation-sigs li {{
            background: #f0f0f0;
            padding: 5px 10px;
            border-radius: 4px;
            font-size: 0.85em;
        }}

        .risk-badge {{
            padding: 4px 12px;
            border-radius: 20px;
            font-weight: bold;
            text-transform: uppercase;
            font-size: 0.75em;
            color: white;
        }}

        .risk-badge.critical {{ background: var(--critical-color); }}
        .risk-badge.high {{ background: var(--high-color); }}
        .risk-badge.medium {{ background: var(--medium-color); }}
        .risk-badge.low {{ background: var(--low-color); }}
        .risk-badge.unknown {{ background: var(--unknown-color); }}

        .churn-score {{
            color: var(--text-secondary);
            font-size: 0.9em;
        }}

        .section {{
            background: var(--card-bg);
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}

        .mutation-bar {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 10px;
        }}

        .mut-label {{
            width: 120px;
            font-size: 0.9em;
            color: var(--text-secondary);
        }}

        .mut-bar-container {{
            flex: 1;
            background: #e0e0e0;
            border-radius: 4px;
            overflow: hidden;
            height: 20px;
        }}

        .mut-bar-fill {{
            height: 100%;
            background: linear-gradient(90deg, #3498db, #2980b9);
            border-radius: 4px;
            transition: width 0.3s ease;
        }}

        .mut-percent {{
            width: 60px;
            text-align: right;
            font-size: 0.9em;
            color: var(--text-secondary);
        }}

        .author-list {{
            list-style: none;
            padding: 0;
            margin: 0;
        }}

        .author-list li {{
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px solid #eee;
        }}

        .author-list li:last-child {{
            border-bottom: none;
        }}

        .author-name {{
            font-weight: 500;
        }}

        .author-count {{
            color: var(--text-secondary);
        }}

        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #e1e4e8;
            text-align: center;
            color: var(--text-secondary);
            font-size: 0.9em;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }}

        th, td {{
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #e1e4e8;
        }}

        th {{
            background: #f8f9fa;
            font-weight: 600;
        }}

        code {{
            background: #f8f9fa;
            padding: 2px 6px;
            border-radius: 4px;
            font-family: 'Consolas', 'Monaco', monospace;
            font-size: 0.9em;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Git Mutation Scan Report</h1>

        <div class="metadata">
            <p><strong>Generated:</strong> {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
            <p><strong>Repository:</strong> <code>{self._escape_html(self.analysis.repo_path)}</code></p>
        </div>

        <h2>Summary</h2>
        <div class="stats-grid">
            <div class="stat-card">
                <div class="value">{self.analysis.total_commits}</div>
                <div class="label">Total Commits</div>
            </div>
            <div class="stat-card">
                <div class="value">{self.analysis.total_files}</div>
                <div class="label">Total Files</div>
            </div>
            <div class="stat-card">
                <div class="value" style="color: #27ae60;">+{self.analysis.total_additions}</div>
                <div class="label">Additions</div>
            </div>
            <div class="stat-card">
                <div class="value" style="color: #e74c3c;">-{self.analysis.total_deletions}</div>
                <div class="label">Deletions</div>
            </div>
            <div class="stat-card">
                <div class="value">{len(self.analysis.authors)}</div>
                <div class="label">Authors</div>
            </div>
            <div class="stat-card">
                <div class="value">{len(self.analysis.hotspots)}</div>
                <div class="label">Hotspots</div>
            </div>
        </div>

        <h2>Hotspots ({len(hotspots)} found)</h2>
        <div class="section">"""

        if hotspots:
            html += hotspot_rows
        else:
            html += "            <p style='color: var(--text-secondary);'>No hotspots detected.</p>"

        html += """        </div>

        <h2>Mutation Spectrum</h2>
        <div class="section">"""

        if spectrum["spectrum"]:
            html += mutation_bars
        else:
            html += "            <p style='color: var(--text-secondary);'>No mutation data available.</p>"

        html += """        </div>

        <h2>Authors</h2>
        <div class="section">"""

        if authors_list:
            html += authors_list
        else:
            html += "            <p style='color: var(--text-secondary);'>No author data available.</p>"

        html += """        </div>

        <div class="footer">
            <p>Report generated by <strong>Git Mutation Scanner</strong></p>
        </div>
    </div>
</body>
</html>"""

        if output_path:
            Path(output_path).write_text(html, encoding="utf-8")
            return output_path

        return html

    def _format_date_range(self) -> str:
        """Format the date range for display."""
        if not self.analysis.start_date and not self.analysis.end_date:
            return "N/A"

        start = (
            self.analysis.start_date.strftime("%Y-%m-%d")
            if self.analysis.start_date
            else "N/A"
        )
        end = (
            self.analysis.end_date.strftime("%Y-%m-%d")
            if self.analysis.end_date
            else "N/A"
        )

        return f"{start} - {end}"

    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters."""
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )


def generate_report(analysis: RepositoryAnalysis, format: str = "text") -> str:
    """
    Convenience function to generate a report in the specified format.

    Args:
        analysis: RepositoryAnalysis containing the scan results
        format: Output format ("text", "json", "markdown", "html")

    Returns:
        Report string in the specified format
    """
    reporter = ReportGenerator(analysis)

    format = format.lower()
    if format in ("json",):
        return reporter.export_to_json()
    elif format in ("markdown", "md"):
        return reporter.export_to_markdown()
    elif format in ("html",):
        return reporter.export_to_html()
    else:  # default to text
        # For text format, return markdown (most readable for CLI)
        return reporter.export_to_markdown()
