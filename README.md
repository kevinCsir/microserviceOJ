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

### ACM 排行榜

开赛后所有人都可查看「排行榜」，只显示题号和成绩。管理员不参与排名。参赛者可在「我的提交」中查看本场记录。排行榜每 15 秒刷新，服务端缓存 5 秒，结束且无待判记录后缓存 10 分钟。

按通过题数降序、总罚时升序、最后通过的提交时间升序排名，三者相同时并列。每题只计第一次通过，自开赛起的整分钟数加上该题通过前的有效错误罚时。答案错误、运行错误、超时默认每次罚 20 分钟，编译错误默认不计罚，系统错误永不计罚。按提交时间、提交编号确定先后，赛后判出的有效提交仍参与结算。

计分规则存储在 `ContestInfo.score_rule`，旧比赛使用默认规则。开赛后锁定题单、开赛时间和计分规则，进行中只允许延长结束时间。榜单根据现有题单、参赛账号和报名时间重算，未新增表字段。若旧比赛曾改过题单或时间，只能按当前保存的数据计算。

- `GET /api/contests/{id}/ranking` 支持 `page`、`page_size`、`keyword`，先排名再筛选。
- `GET /api/contests/{id}/me` 返回个人名次、罚时和逐题统计。
- `GET /api/contests/{id}/submissions` 分页返回本人在比赛期间且报名后提交的记录。

### 测试

集成测试使用独立的临时 MySQL 8 实例，要求本地 socket 支持 root 免密连接。测试创建并清理随机名称的测试库，模拟消息发布。安装 API 依赖及 httpx 后，在 `oj-api` 下运行：

```sh
OJ_TEST_MYSQL_SOCKET=/path/to/mysql.sock python -m unittest discover -s tests -v
```
