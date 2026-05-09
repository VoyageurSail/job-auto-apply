# job-auto-apply

多招聘平台自动化简历投递工具。支持桌面 GUI 和命令行两种模式。

## 支持的平台

| 平台 | 状态 | 需要登录 |
|------|------|---------|
| 前程无忧 (51job) | ✅ 稳定运行 | 否 |
| 智联招聘 (zhaopin) | ✅ 稳定运行 | 是 |
| 猎聘 (liepin) | ⚠️ 投递需登录 | 是 |
| Boss直聘 (boss) | ❌ 反爬拦截 | — |

## 快速开始

```bash
# 安装依赖
uv sync

# 桌面界面（推荐）
uv run python main.py --gui

# 命令行：指定平台
uv run python main.py --51job
uv run python main.py --zhaopin
uv run python main.py --liepin

# 导出今日报告
uv run python main.py --report
```

首次运行会自动打开 Edge 浏览器窗口。对于需要登录的平台，脚本会等待 120 秒供你完成登录。

## 桌面界面

运行 `--gui` 启动 PyQt5 桌面程序：

- **平台选择** — 单选切换要投递的平台
- **搜索参数** — 关键词、城市、薪资下限（本次运行临时生效）
- **公司黑名单** — 增删管理，保存后永久生效
- **定时任务** — 设定时间，工作日自动运行
- **统计面板** — 今日投递/过滤/失败数量
- **日志面板** — 实时显示运行日志
- **导出报告** — 一键导出 Excel

## 配置

编辑 `config/settings.yaml`：

```yaml
platforms:
  - "51job"
  - "zhaopin"

search:
  keywords: ["Python开发", "后端开发"]
  cities: ["北京", "上海"]
  salary_min: 15000
```

公司黑名单和薪资下限也可以在桌面界面直接修改。

## 项目结构

```
├── main.py                 # 入口（CLI + GUI）
├── config/
│   ├── settings.yaml       # 主配置
│   └── filter_rules.yaml   # 过滤规则
├── src/
│   ├── gui.py              # PyQt5 桌面界面
│   ├── scheduler.py        # 任务调度
│   ├── platforms/
│   │   ├── base.py         # 平台基类
│   │   ├── wuyou.py        # 前程无忧
│   │   ├── zhaopin.py      # 智联招聘
│   │   ├── liepin.py       # 猎聘
│   │   └── boss.py         # Boss直聘
│   ├── infra/
│   │   ├── browser.py      # Edge CDP 控制
│   │   └── throttle.py     # 频率限制
│   ├── core/
│   │   ├── filter.py       # 过滤引擎
│   │   └── exporter.py     # Excel 导出
│   ├── models/
│   │   └── db.py           # SQLite 数据库
│   └── utils/
│       └── logger.py       # 日志
└── data/
    └── applications.db     # 投递记录
```

## 技术栈

- **Python 3.13+**
- **Playwright** — 浏览器 CDP 控制
- **PyQt5** — 桌面界面
- **SQLAlchemy** — 数据库
- **pandas / openpyxl** — Excel 导出
