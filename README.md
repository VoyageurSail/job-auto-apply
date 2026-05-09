# 多平台自动投递系统

基于 Playwright CDP 的多招聘平台简历自动投递工具。

## 支持的平台

| 平台 | 状态 | 需要登录 |
|------|------|---------|
| 前程无忧 (51job) | ✅ 稳定运行 | 否 |
| 智联招聘 (zhaopin) | ✅ 稳定运行 | 是 |
| 猎聘 (liepin) | ⚠️ 搜索正常，投递需登录 | 是 |
| Boss直聘 (boss) | ❌ 反爬拦截 | — |

## 快速开始

```bash
# 安装
git clone <repo-url>
cd boss_auto_apply
uv sync

# 前程无忧（无需登录）
uv run python main.py --51job

# 智联招聘（需要先手动登录）
uv run python main.py --zhaopin

# 猎聘
uv run python main.py --liepin

# 全部平台
uv run python main.py --all

# 导出报告
uv run python main.py --report
```

首次运行会自动打开 Edge 浏览器窗口。对于需要登录的平台，脚本会等待 120 秒供你完成登录。

## 配置

编辑 `config/settings.yaml`：

```yaml
# 启用的平台
platforms:
  - "51job"
  - "zhaopin"

# 搜索关键词和城市
search:
  keywords: ["Python开发", "后端开发"]
  cities: ["北京", "上海"]
  salary_min: 15000

# 公司黑名单
blocked_companies:
  - "外包"
  - "劳务派遣"
```

### 薪资过滤

修改 `search.salary_min` 即可，低于该值的职位自动跳过。

### 黑名单

`blocked_companies` 匹配公司名称关键词。更详细的过滤规则见 `config/filter_rules.yaml`。

## 投递记录

所有投递记录存储在 `data/applications.db`（SQLite）。运行 `--report` 导出 Excel 报告到 `reports/` 目录。

## 项目结构

```
├── main.py                      # 入口
├── config/
│   ├── settings.yaml            # 主配置
│   └── filter_rules.yaml        # 过滤规则
├── src/
│   ├── platforms/               # 各平台适配器
│   │   ├── base.py              # 基类
│   │   ├── wuyou.py             # 前程无忧
│   │   ├── zhaopin.py           # 智联招聘
│   │   ├── liepin.py            # 猎聘
│   │   └── boss.py              # Boss直聘
│   ├── infra/
│   │   ├── browser.py           # Edge CDP 浏览器管理
│   │   └── throttle.py          # 频率限制
│   ├── core/
│   │   ├── filter.py            # 过滤引擎
│   │   └── exporter.py          # Excel 导出
│   ├── models/
│   │   └── db.py                # SQLite 数据库
│   └── scheduler.py             # 任务调度
└── data/
    └── applications.db          # 投递记录
```

## 技术栈

- **Python 3.13+**
- **Playwright** — 浏览器 CDP 控制
- **SQLAlchemy** — 数据库 ORM
- **pandas / openpyxl** — Excel 报告导出
- **loguru** — 日志
- **APScheduler** — 定时调度（预留）
