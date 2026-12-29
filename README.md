# Microservice OJ

第一版包含 `oj-api`、`oj-judge`、MySQL 和 RabbitMQ。

```bash
docker compose up --build
```

API 地址是 `http://localhost:8000`。前端页面由 `oj-api` 直接分发。

## 比赛

管理员在「管理后台 → 比赛管理」中创建比赛、编辑 Markdown 说明并排列题目。每道题最多属于一场比赛，归属只能在创建或编辑比赛时调整。新建题目在加入比赛前公开可见，移出比赛后会回到公开题库。

比赛时间按浏览器本地时区输入，接口使用带时区的时间，数据库保存 UTC。报名在比赛结束前开放，普通用户只有在报名后且处于 `[start_time, end_time)` 时才能查看和提交赛题。管理员可以提前预览题目和测试提交。

API 容器启动时自动执行 `python -m app.migrate`，对已有库和新库应用 `migrations/002_contests.sql`。直接运行 API 时，在 `oj-api` 目录下先执行同一命令。首次迁移需要建表、修改表和创建外键的权限。

集成测试使用独立的临时 MySQL 8 实例，要求本地 socket 支持 root 免密连接。测试创建并清理随机名称的测试库，模拟消息发布。安装 API 依赖及 httpx 后，在 `oj-api` 下运行：

```sh
OJ_TEST_MYSQL_SOCKET=/path/to/mysql.sock python -m unittest discover -s tests -v
```
