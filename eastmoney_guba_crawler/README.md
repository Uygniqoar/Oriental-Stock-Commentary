# 论坛帖子列表抓取工具

按指定时间范围抓取目标站点的帖子标题、发布时间和帖子链接，导出为按标的拆分的 `CSV` / `Excel`。

当前推荐入口是 `crawl_002049_playwright.py`，它已经演化为通用单标的抓取脚本，不再只服务单一代码。

## 采集范围

- 标的池：在 `config.py` 中维护
- 默认时间范围：可通过命令行参数覆盖
- 核心字段：`stock_code`、`stock_name`、`title`、`post_time`、`post_url`
- 数据来源：目标站点公开页面 / 页面内异步列表接口

## 当前推荐用法

### 单只股票从头重跑

```bash
python crawl_002049_playwright.py ^
  --stock-code 600000 ^
  --stock-name 示例标的 ^
  --start-date "2025-01-01 00:00" ^
  --end-date "2025-12-31 23:59" ^
  --start-page 1 ^
  --max-pages 1000 ^
  --fresh-start
```

### 单只股票续跑

适合某只股票已经跑到一半，需要从指定页继续补。

```bash
python crawl_002049_playwright.py ^
  --stock-code 600000 ^
  --stock-name 示例标的 ^
  --start-date "2025-01-01 00:00" ^
  --end-date "2025-12-31 23:59" ^
  --start-page 501 ^
  --max-pages 500
```

### 并行跑多只股票

建议在多个终端分别启动，每只股票写自己的输出文件，互不覆盖。

```bash
python crawl_002049_playwright.py --stock-code 600000 --stock-name 示例A --start-date "2025-01-01 00:00" --end-date "2025-12-31 23:59" --start-page 1 --max-pages 1200 --fresh-start
python crawl_002049_playwright.py --stock-code 600001 --stock-name 示例B --start-date "2025-01-01 00:00" --end-date "2025-12-31 23:59" --start-page 1 --max-pages 1200 --fresh-start
```

## 参数说明

- `--stock-code`：6 位股票代码
- `--stock-name`：股票名称；不传时按 `config.py` 自动匹配
- `--start-date`：开始时间
- `--end-date`：结束时间
- `--start-page`：从哪一页开始抓
- `--max-pages`：本次最多抓多少页
- `--fresh-start`：忽略已有导出文件，从头覆盖重跑

## 输出规则

结果默认写入 `output/`，按标的单独保存。

示例：

- `600000_stock_20250101_20251231.csv`
- `600001_stock_20250101_20251231.csv`

同名 `xlsx` 文件会按检查点同步导出。

## 项目结构

```text
eastmoney_guba_crawler/
├── config.py
├── crawl_002049_playwright.py
├── crawler.py
├── parser.py
├── cleaner.py
├── main.py
├── requirements.txt
├── output/
├── logs/
├── .tmp/
└── .pw-browsers/
```

## 依赖安装

`requirements.txt` 里保留了基础依赖；当前推荐脚本额外依赖 `playwright` 和 `curl_cffi`。

```bash
pip install -r requirements.txt
pip install playwright curl_cffi
python -m playwright install chromium
```

## 当前抓取实现

- 优先使用浏览器上下文中的异步列表接口抓取深分页
- 深分页列表接口由目标站点前端页面驱动
- 当前已确认按 `sorttype=0` 的时间线更稳定
- 页面 HTML 解析、`requests`、`curl_cffi` 作为补救兜底
- 导出前按 `post_url` 去重
- 时间统一保留到分钟
- 单页失败会重试，不会直接跳页

## 文件说明

- `crawl_002049_playwright.py`：当前实际使用的通用抓取主脚本
- `config.py`：标的池、默认时间范围、输出目录等配置
- `main.py`：早期入口，当前不是主运行路径
- `parser.py` / `crawler.py`：早期解析和请求逻辑保留
- `output/`：按标的拆分的正式结果文件
- `logs/`：运行日志

## 开源前建议

- 将示例命令中的代码、名称、时间范围替换成你自己的公开示例
- 检查 `config.py` 中是否还保留了你的私有标的池或默认参数
- 检查 `logs/`、`output/`、`.tmp/` 中是否仍有本地运行痕迹
- 如不希望公开目标站点信息，可继续把代码中的站点常量抽到环境变量或本地配置文件

## 注意事项

- 仅抓取公开网页内容
- 不要在同一标的上同时启动两条写入同一输出文件的任务
- 若续跑前不确定上次停到哪一页，先检查对应 CSV 的最旧时间和最大 `list_page`
- 如需完全重建某只标的结果，使用 `--fresh-start`
- `main.py` 文档和旧聚合导出逻辑仍保留，但当前不作为推荐入口
