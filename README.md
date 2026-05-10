# 东方财富股吧帖子抓取工具

一个用于抓取东方财富股吧帖子列表数据的 Python 工具，支持采集帖子标题、真实发帖时间、帖子链接等信息，并导出为 `CSV` / `Excel` 文件。

## 功能简介

本项目主要用于按时间范围抓取东方财富股吧指定股票的帖子数据，核心能力包括：

- 抓取帖子标题
- 抓取帖子详情页中的真实发帖时间
- 提取帖子链接
- 按股票分别导出结果文件
- 支持从指定页继续抓取
- 支持从头覆盖重跑
- 支持深分页抓取
- 自动去重，避免重复写入相同帖子
- 单页失败自动重试，尽量减少中途中断带来的影响

## 适用场景

适合以下场景：

- 股票股吧舆情采集
- 帖子时间序列分析
- 文本情绪分析前的数据准备
- 指定时间区间内的历史帖子回溯

## 运行环境

建议环境：

- Python `3.10` 及以上
- Windows / Linux / macOS
- 可正常联网
- 本地可安装 Playwright Chromium 浏览器

## 安装步骤

### 1. 克隆仓库

```bash
git clone https://github.com/Uygniqoar/Oriental-Stock-Commentary.git
cd Oriental-Stock-Commentary/eastmoney_guba_crawler
```

### 2. 安装基础依赖

```bash
pip install -r requirements.txt
```

### 3. 安装额外依赖

当前推荐脚本依赖 `playwright` 和 `curl_cffi`：

```bash
pip install playwright curl_cffi
python -m playwright install chromium
```

## 如何运行

当前推荐使用 `crawl_002049_playwright.py` 作为主入口。虽然文件名保留了早期命名，但它现在已经是通用的单股票抓取脚本。

### 方式一：从头抓取一只股票

```bash
python crawl_002049_playwright.py ^
  --stock-code 603019 ^
  --stock-name 中科曙光 ^
  --start-date "2025-04-01 00:00" ^
  --end-date "2026-05-08 23:59" ^
  --start-page 1 ^
  --max-pages 100 ^
  --fresh-start
```

### 方式二：从指定页继续抓取

适合已经抓到一部分数据，想从中断位置继续补抓的情况：

```bash
python crawl_002049_playwright.py ^
  --stock-code 300502 ^
  --stock-name 新易盛 ^
  --start-date "2025-04-01 00:00" ^
  --end-date "2026-05-08 23:59" ^
  --start-page 101 ^
  --max-pages 200
```

### 方式三：在多个终端分别运行多只股票

建议不同股票使用不同终端分别运行，每只股票输出到自己的文件，避免互相覆盖。

示例：

```bash
python crawl_002049_playwright.py --stock-code 002230 --stock-name 科大讯飞 --start-date "2025-04-01 00:00" --end-date "2026-05-08 23:59" --start-page 1 --max-pages 300 --fresh-start
```

```bash
python crawl_002049_playwright.py --stock-code 300308 --stock-name 中际旭创 --start-date "2025-04-01 00:00" --end-date "2026-05-08 23:59" --start-page 1 --max-pages 300 --fresh-start
```

## 参数说明

- `--stock-code`：股票代码，6 位数字
- `--stock-name`：股票名称
- `--start-date`：开始时间，格式如 `2025-04-01 00:00`
- `--end-date`：结束时间，格式如 `2026-05-08 23:59`
- `--start-page`：从第几页开始抓取
- `--max-pages`：本次最多抓取多少页
- `--fresh-start`：忽略已有结果文件，从头重新抓取

## 输出结果

抓取结果默认输出到 `output/` 目录，并按股票分别保存。

示例输出文件：

- `002230_stock_20250401_20260508.csv`
- `300308_stock_20250401_20260508.csv`
- `300502_stock_20250401_20260508.csv`
- `603019_stock_20250401_20260508.csv`

同时也会生成对应的 `xlsx` 文件，便于直接查看和后续整理。

## 抓取逻辑说明

本项目的处理逻辑大致如下：

- 先抓取股吧列表页中的帖子标题和帖子链接
- 再结合页面结构和接口结果提取帖子信息
- 尽量以真实发帖时间为准，而不是直接使用列表页可能存在偏差的展示时间
- 导出前按 `post_url` 去重
- 最终按时间整理并输出

## 使用建议

- 首次运行建议先抓少量页数，确认环境和页面结构正常
- 单只股票抓取时，尽量不要同时启动多个进程写同一个输出文件
- 如果已经有部分结果，优先使用续跑方式，而不是每次都从头开始
- 如果页面结构变化，优先检查 `parser.py` 与主抓取脚本中的解析逻辑

## 注意事项

- 本项目仅面向公开页面信息抓取
- 请合理控制请求频率，避免对目标站点造成不必要压力
- 页面结构、接口参数、反爬策略都可能发生变化，必要时需根据实际情况调整代码
- 本项目更适合研究、学习和数据分析用途，使用时请遵守相关网站规则及当地法律法规

## 依赖文件说明

- `crawl_002049_playwright.py`：当前主要使用的通用抓取脚本
- `config.py`：默认配置和股票相关配置
- `crawler.py`：请求层逻辑
- `parser.py`：页面解析逻辑
- `cleaner.py`：数据清洗相关逻辑
- `main.py`：早期入口，当前不是主要运行方式

## 快速开始

如果只想先快速测试是否能跑通，可以直接执行：

```bash
python crawl_002049_playwright.py ^
  --stock-code 603019 ^
  --stock-name 中科曙光 ^
  --start-date "2025-04-01 00:00" ^
  --end-date "2025-04-10 23:59" ^
  --start-page 1 ^
  --max-pages 5 ^
  --fresh-start
```

如果这一步能正常输出文件，说明环境已经基本配置完成，后续再逐步扩大抓取范围即可。
