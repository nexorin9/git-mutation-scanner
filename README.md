# Git Mutation Scanner

用生物突变模型分析代码变更与 bug 关系的工具。

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## 简介

Git Mutation Scanner 将文件变更类比为生物突变，通过熵理论和突变谱分析，识别代码库中的高风险区域（hotspots）。工具分析提交历史，提取变更模式，并将文件变异谱可视化，帮助开发者理解代码演化规律和潜在问题。

## 核心概念

| 概念 | 说明 |
|------|------|
| Hotspot | 高变更频率和高熵值的文件，通常是代码风险密集区 |
| 熵 (Entropy) | 衡量文件变更的随机性和复杂度 |
| 突变谱 (Mutation Spectrum) | 文件变更模式的分类，如插入、删除、修改、重命名 |
| 变更类型 | insertion (新增), deletion (删除), modification (修改), renaming (重命名) |

## 安装

### 环境要求

- Python >= 3.10
- Git 已安装并配置

### 使用 pip 安装

```bash
pip install git-mutation-scanner
```

### 从源码安装

```bash
# 克隆或下载项目
cd git-mutation-scanner

# 安装依赖
pip install -r requirements.txt

# 安装到本地环境
pip install -e .
```

### 验证安装

```bash
git mutation-scanner --help
```

## 快速开始

### 扫描本地 Git 仓库

```bash
# 扫描当前目录的 Git 仓库（文本格式输出）
git mutation-scanner scan .

# 使用详细模式查看分析过程
git mutation-scanner scan ./path/to/repo --verbose
```

### 分析示例仓库

```bash
# 扫描示例仓库
git mutation-scanner scan ./data/sample_repo --output-format text

# 生成 JSON 报告
git mutation-scanner scan ./data/sample_repo --output-format json --output reports/report.json

# 分析所有提交（完整深度）
git mutation-scanner scan ./data/sample_repo --depth full

# 生成 HTML 报告（带可视化）
git mutation-scanner scan ./data/sample_repo --output-format html
```

### 查看示例报告

我们提供了一个示例报告，展示了工具的输出能力：

- **在线示例报告**: `docs/example_report/demo-report.html` - HTML 格式的完整分析报告

该报告是使用本工具分析一个包含 51 次提交的示例 Git 仓库生成的，展示了：
- 仓库统计摘要（提交数、文件数、添加/删除行数）
- Hotspot 检测结果（带风险级别着色）
- 详细的熵值和变更模式分析

### 自定义分析参数

```bash
# 调整 hotspot 阈值（仅显示高风险文件）
git mutation-scanner scan . --hotspot-threshold 3.0

# 限制分析深度（只分析最近 100 次提交）
git mutation-scanner scan . --depth 100

# 使用自定义配置文件
git mutation-scanner scan . --config my-config.yaml

# 生成默认配置文件
git mutation-scanner --generate-config --config-out ./config.yaml
```

### 查看分析报告

```bash
# 扫描后生成详细报告
git mutation-scanner scan . --output-format text
git mutation-scanner report  # 显示上次分析的报告
```

## CLI 命令参考

### 基本用法

```bash
git mutation-scanner [GLOBAL_OPTIONS] COMMAND [COMMAND_OPTIONS] [ARGS]
```

### 全局选项

| 选项 | 说明 |
|------|------|
| `-v, --verbose` | 启用详细输出，显示分析过程详情 |
| `--repo, -r PATH` | 指定 Git 仓库路径 |
| `--config, -c PATH` | 指定配置文件路径 |
| `--generate-config` | 生成默认配置文件 |
| `--config-out PATH` | 指定配置文件输出路径 |

### 子命令

#### `scan` - 扫描仓库

扫描 Git 仓库并分析突变模式。

```bash
git mutation-scanner scan <path> [OPTIONS]
```

**位置参数：**
- `path` - Git 仓库路径（必须存在）

**选项：**
| 选项 | 说明 |
|------|------|
| `--output-format, -o TYPE` | 输出格式：text（默认）、json、html |
| `--depth, -d NUM` | 最大分析提交数（None 表示全部） |
| `--hotspot-threshold, -t NUM` | Hotspot 检测阈值（覆盖配置） |
| `--full, -f` | 分析所有提交（覆盖 depth 设置） |

**示例：**
```bash
git mutation-scanner scan ./my-project --output-format json
git mutation-scanner scan . --full --verbose
```

#### `analyze` - 分析仓库（别名）

与 `scan` 命令功能相同，是其别名。

```bash
git mutation-scanner analyze <path> [OPTIONS]
```

#### `report` - 生成报告

生成上次扫描的详细分析报告。

```bash
git mutation-scanner report
```

**说明：** 需要先运行 `scan` 或 `analyze` 命令。

## 配置文件

### 配置文件位置

默认配置文件路径：`config/default.yaml`

### 配置文件示例

完整的配置文件示例：

```yaml
# 仓库扫描设置
repository:
  max_depth: null           # 分析最大深度（null 表示不限制）
  full_analysis: false      # 是否分析所有提交
  start_date: null          # 开始日期（ISO 格式）
  end_date: null            # 结束日期（ISO 格式）

# Hotspot 检测设置
hotspot:
  min_churn_threshold: 2.0   # 最小 churn 分数
  min_changes: 3             # 最小变更次数
  entropy_threshold: 0.5     # 熵值阈值
  mutation_threshold: 0.4    # 突变率阈值
  weights:
    entropy: 0.3             # 时间熵权重
    mutation: 0.3            # 突变频率权重
    recent: 0.2              # 最近活动权重
    author_entropy: 0.2      # 作者分布权重
  time_decay:
    half_life_days: 30       # 时间衰减半衰期（天）

# 分析设置
analysis:
  include_authors: true          # 是否包含作者信息
  calculate_mutations: true      # 是否计算突变谱
  calculate_entropy: true        # 是否计算熵指标

# 输出设置
output:
  format: "text"         # 默认输出格式
  verbose: false         # 是否详细输出
  output_dir: null       # 报告输出目录

# 可视化设置
visualization:
  enabled: true          # 是否启用可视化
  format: "png"          # 图表格式（png、svg）
  figure_size:
    width: 10            # 宽度（英寸）
    height: 6            # 高度（英寸）

# 统计设置
statistics:
  perform_significance_test: true   # 是否进行显著性检验
  alpha: 0.05                       # 显著性水平
  bonferroni_correction: true       # 是否应用 Bonferroni 校正

# 缓存设置
cache:
  enabled: true          # 是否启用缓存
  cache_dir: ".cache"    # 缓存目录
  duration_days: 7       # 缓存有效期（天）
```

### 命令行参数覆盖配置

命令行参数会覆盖配置文件中的设置：

```bash
# 使用配置文件，但覆盖某些参数
git mutation-scanner scan . --config my-config.yaml --hotspot-threshold 3.0
```

## 输出格式

### Text 格式（默认）

终端友好的文本报告，包含颜色高亮：

```bash
git mutation-scanner scan . --output-format text
```

输出包含：
- 扫描摘要
- Hotspots 列表（按风险级别着色）
- 风险级别说明

### JSON 格式

结构化 JSON 数据，便于程序处理：

```bash
git mutation-scanner scan . --output-format json
```

输出包含：
- 仓库路径和分析时间戳
- 摘要统计（提交数、文件数、增删行数）
- 日期范围
- 作者统计
- Hotspots 详细信息

### HTML 格式

包含样式和图表的 HTML 报告：

```bash
git mutation-scanner scan . --output-format html > report.html
```

输出包含：
- 完样式的 HTML 页面
- 统计摘要卡片
- Hotspots 列表（带风险徽章）
- 突变谱可视化条形图
- 作者贡献列表

## Web API 支持

Git Mutation Scanner 还提供基于 FastAPI 的 Web API，支持：

- 异步仓库分析任务
- 任务状态查询
- 结果检索
- 批量分析
- CORS 支持

### 启动 Web 服务

```bash
# 启动 API 服务器
uvicorn src.web.api:app --host 0.0.0.0 --port 8000
```

### API 文档

服务启动后，访问以下 URL 查看交互式 API 文档：

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### 主要端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/healthz` | GET | 健康检查 |
| `/info` | GET | API 信息 |
| `/analyze` | POST | 分析仓库（异步） |
| `/status/{task_id}` | GET | 查询任务状态 |
| `/results/{task_id}` | GET | 获取完整结果 |
| `/hotspots/{task_id}` | GET | 仅获取 hotspots |
| `/batch-analyze` | POST | 批量分析多个仓库 |

### API 示例

```bash
# 分析仓库
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "repo_path": "/path/to/repo",
    "include_hotspots": true
  }'

# 查询任务状态
curl http://localhost:8000/status/{task_id}

# 获取结果
curl http://localhost:8000/results/{task_id}
```

## 输出示例

### Text 格式输出示例

```
============================================================
GIT MUTATION SCAN RESULTS
============================================================

Repository: /path/to/repo
Commits analyzed: 150
Files changed: 45
Total additions: 12500
Total deletions: 3200

----------------------------------------
HOTSPOTS (5 found)
----------------------------------------
  src/core/models.py
    Churn Score: 4.250
    Risk Level: HIGH
    Commits: 25 (recent: 10)

  src/analyzers/git_analyzer.py
    Churn Score: 3.800
    Risk Level: HIGH
    Commits: 30 (recent: 15)
```

### JSON 格式输出示例

```json
{
  "repo_path": "/path/to/repo",
  "timestamp": "2026-03-16T10:30:00",
  "summary": {
    "total_commits": 150,
    "total_files": 45,
    "total_additions": 12500,
    "total_deletions": 3200
  },
  "hotspots": {
    "src/core/models.py": {
      "file_path": "src/core/models.py",
      "churn_score": 4.250,
      "risk_level": "HIGH",
      "total_commits": 25
    }
  }
}
```

### HTML 格式输出示例

HTML 报告包含一个完整的网页，展示：
- 统计摘要卡片网格
- Hotspots 列表（带风险颜色编码）
- 突变谱可视化
- 作者贡献列表

## 故障排除

### 常见问题

#### 1. "Not a git repository" 错误

**问题：** 运行命令时出现 `Not a git repository` 错误

**解决方案：**
```bash
# 确认当前目录是 Git 仓库
git status

# 如果不是，初始化 Git 仓库
git init

# 或指定正确的仓库路径
git mutation-scanner scan /path/to/git/repo
```

#### 2. "No hotspots detected" 警告

**问题：** 扫描完成但没有检测到 hotspots

**可能原因：**
- 仓库的变更频率较低
- 当前的阈值设置过高

**解决方案：**
```bash
# 降低 hotspot 阈值
git mutation-scanner scan . --hotspot-threshold 1.0

# 或分析更深的历史
git mutation-scanner scan . --full
```

#### 3. 性能问题（大型仓库）

**问题：** 分析大型仓库时速度很慢或内存不足

**解决方案：**
```bash
# 限制分析深度
git mutation-scanner scan . --depth 100

# 禁用可视化以加速
# 在配置文件中设置 visualization.enabled: false
```

#### 4. 权限错误

**问题：** 无法访问某些文件或目录

**解决方案：**
```bash
# 确保有读取权限
# Windows: 右键文件 -> 属性 -> 安全 -> 编辑
# Linux/Mac: chmod read permission
```

#### 5. 依赖安装失败

**问题：** `pip install` 时出现依赖冲突

**解决方案：**
```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 升级 pip
pip install --upgrade pip

# 重新安装
pip install -r requirements.txt
```

### 配置相关

#### 如何查看当前配置

```bash
# 生成默认配置并查看
git mutation-scanner --generate-config --config-out ./current-config.yaml
cat current-config.yaml
```

#### 如何重置配置

```bash
# 删除自定义配置文件，使用默认配置
rm ./.config.yaml
```

### 调试模式

启用详细模式获取更多信息：

```bash
git mutation-scanner scan . --verbose
```

详细模式会显示：
- 每个分析步骤的详细信息
- 收集的提交数量
- 发现的文件变更
- Hotspot 检测过程

## 项目结构

完整的项目结构：

```
git-mutation-scanner/
├── src/
│   ├── core/         # 核心数据模型
│   │   ├── models.py       # Commit, FileChange, Hotspot 等模型
│   │   └── __init__.py
│   ├── analyzers/    # 各类分析器
│   │   ├── git_analyzer.py        # Git 仓库分析器
│   │   ├── entropy_calculator.py  # 熵计算器
│   │   ├── mutation_analyzer.py   # 突变谱分析器
│   │   ├── hotspot_detector.py    # Hotspot 检测器
│   │   └── bug_analyzer.py        # Bug 关联分析器
│   ├── cli/          # 命令行界面
│   │   └── main.py      # CLI 入口
│   ├── web/          # Web API 和服务
│   ├── visualizers/  # 可视化模块
│   │   └── base_visualizer.py
│   ├── statistics/   # 统计分析模块
│   │   └── significance.py
│   ├── cache/        # 缓存模块
│   │   └── manager.py
│   ├── config.py     # 配置加载器
│   ├── sample_generator.py  # 示例仓库生成器
│   └── reporter.py   # 报告生成器
├── tests/            # 单元测试
│   ├── test_models.py
│   ├── test_git_analyzer.py
│   ├── test_entropy_calculator.py
│   ├── test_mutation_analyzer.py
│   ├── test_hotspot_detector.py
│   ├── test_bug_analyzer.py
│   ├── test_cli.py
│   ├── test_reporter.py
│   ├── test_sample_generator.py
│   ├── test_visualizers.py
│   ├── test_significance.py
│   ├── test_cache.py
│   └── __init__.py
├── data/             # 示例数据
│   └── sample_repo/  # 示例 Git 仓库
├── config/           # 配置文件
│   └── default.yaml  # 默认配置
├── docs/             # 文档
├── README.md         # 项目文档
├── requirements.txt  # 依赖列表
└── pyproject.toml    # 项目配置
```

## 贡献

欢迎提交 Issue 和 Pull Request！

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
