# PR 事件入站总线：引入判定与设计

> 状态：设计草案（2026-12-08）。本轮只做设计，未改动任何代码。
> 结论可直接用于决定是否立项；若通过，再拆成 OpenSpec change（proposal / design / tasks）。

---

## 0. 结论（TL;DR）

你观察到的是三个现象，它们的成因**不是同一个东西**，所以不能用同一个手段解决：

| 现象 | 真实成因 | 能治它的机制 |
|---|---|---|
| 接口响应慢 | 请求内同步跑完整个 upsert：实体同步可能回调 Git provider（超时 10s/30s）、写权限、缓存失效、SSE 发布，最后才 commit | **异步摄取**（先落盘再返回），不是 MQ |
| 事件会丢 | 请求内没有落盘边界：commit 前崩溃、鉴权/校验失败、被限流 429，都不会留下任何记录 | **生产侧 outbox**，不是 MQ |
| 突发顶不住 | 没有缓冲层，并发直接压到 MySQL 与 provider；4 个 uvicorn worker 各自直连 | **broker + prefetch**（缓冲 + 按容量消费） |

由此得到三条判定：

1. **只上 broker 解决不了你的两个主诉。** 保持同步 upsert、只在结尾 publish，响应照样慢；publish 之前进程挂了照样丢。MQ 只是三段改造里的第三段。
2. **必须的组合是「生产侧 outbox → broker → 独立 consumer」**，且业务逻辑只保留一份（复用 `ReviewService.upsert_review`）。
3. **broker 选 RabbitMQ，不选 Kafka。** 量级（估算 0.5 事件/秒均值、20–50/秒突发）远在 RabbitMQ 舒适区内；Kafka 的独有能力（重置 offset 回放、多消费组）在你这里没有对应需求，却要付 KRaft/分区/再平衡的运维与调试成本。

顺序上建议分两段：**Phase 0 先把"不丢 + 不慢"做掉（不需要 broker）**，**Phase 1 再上 RabbitMQ 换取突发缓冲与运维工具**。Phase 1 的触发条件在 §2.4 给成了可证伪的阈值，而不是"感觉需要"。

---

## 1. 现状证据（设计的前提）

以下都已在代码中核对，不是推测：

| 事实 | 位置 | 对设计的影响 |
|---|---|---|
| 唯一的写入口是通用 `POST /api/v1/reviews`，没有 Git provider 原始事件入口 | `src/api/v1/endpoints/reviews.py:152` | 上游适配器（把 webhook 归一化成 `ReviewCreate`）在本仓库之外，**契约变更需要跨团队协商** |
| 机器调用方用 Bearer 或 HMAC 鉴权，两者都没有则 401 | `src/api/v1/endpoints/reviews.py:63-113`，`src/utils/webhook_signature.py` | 新摄取路由必须沿用同一鉴权，不能开匿名写口 |
| 整个 upsert 在请求内同步完成，末尾才 commit | `src/services/review_service.py:646-899` | 这正是"慢"的根因；也是"commit 前崩溃即丢"的根因 |
| upsert 内部会调 provider 接口（实体同步） | `src/services/entity_sync_service.py` | 消费端也会有秒级耗时，因此消费吞吐必须按 provider 延迟估，不能按 DB 延迟估 |
| 失败时另开事务写 `pull_request_review_raw`，并告警 | `src/services/review_service.py:871-899` | 已有"失败可见"的雏形，但只能覆盖进入 upsert 之后的失败 |
| `pull_request_review_raw` 存的是归一化 payload，成功即删，无唯一键 | `src/models/pull_request.py:576-657`，`review_service.py:796` | **不能当作 outbox 使用**（无投递状态、无去重、无事件 id） |
| `ReviewAlreadyExistsException` 被端点按未知异常处理 → 500 | `src/services/review_service.py:551-553`，`reviews.py:205-214` | 并发重复投递会变成 500，触发上游重试；消费端必须把它当**成功** |
| 全局限流按客户端 IP，默认 1000 次/60s | `src/main.py:247`，`src/core/middleware.py:124-162`，`config.py:239-241` | 全部 webhook 通常来自同一个代理 IP，**16.7 次/秒就是全站共享上限**，突发 50/秒的 PR 事件必然 429 |
| 部署是单容器 `uvicorn --workers 4` + MySQL + Redis，没有 worker 服务 | `Dockerfile:41`，`docker-compose.yml` | 新增消费进程需要独立 service，否则 4 个 worker 会各自起消费者并抢同一批消息 |
| `TASK_QUEUE_ENABLED` / `MAX_RETRIES` 是未使用的占位符 | `src/core/config.py:429-430` | 可以复用命名，也可以顺手删掉，避免两套词汇 |
| SSE 走 Redis publish，跨进程可达 | `src/services/review_service.py:212` | 消费者在独立进程里也能正确通知前端，**不需要改前端** |
| upsert 不读 `_allowed_pairs` | 仅读路径使用（`:1035` 等） | 消费者可以 `ReviewService(metrics_collector=metrics)` 直接构造，无需用户上下文 |
| 无 `FOR UPDATE SKIP LOCKED` 先例；测试用内存 SQLite | `tests/conftest.py` | outbox 认领 SQL 必须方言感知，MySQL 走 `SKIP LOCKED`，SQLite 走普通 select |

---

## 2. 引入判定

### 2.1 量级估算（请用真实监控替换）

假设条件（**待你用 Prometheus 校准**，不要拿它当结论）：

- 100+ 项目，平均每项目每天 30 个 PR，每个 PR 生命周期产生 5 个事件（创建、逐文件评审、状态变更、合并）
- 合计 ≈ 15,000 事件/天；集中在 8 小时工作日 → 均值 **0.5/秒**
- 突发来源：CI 批量提交、仓库迁移/全量同步、PR 重放、同一 PR 多文件连续评审 → 峰值 **20–50/秒**

消费侧：一次 upsert 含 provider 调用，假设 P50 200ms、P95 2s（provider 超时上限 10s）。串行 ≈ 5/秒；prefetch 8 + 并发 8 ≈ 20–40/秒。

结论：**均值一台 worker 就够，峰值需要 2–3 台或更大的 prefetch**。这个量级既不需要 Kafka，也不需要用 MQ 来"扛流量"；MQ 的真实价值是**把突发吸收在 broker 里，而不是压在 MySQL 和 provider 上**。

校准方法：现有 `OperationTimer(operation_type="review")` 已记录延迟，`metrics.increment_pull_request` 有请求量。跑一周后取 review 操作的 P95 与请求速率峰值，代入上面的公式即可。

### 2.2 四个方案

| | A. 维持现状 + 补丁 | B. outbox only（Phase 0） | C. outbox + RabbitMQ（Phase 1） | D. outbox + Kafka |
|---|---|---|---|---|
| 响应延迟 | 不变（秒级） | **解决**（<50ms） | 解决 | 解决 |
| 不丢事件 | 不解决 | **解决** | 解决 | 解决 |
| 突发缓冲 | 无 | 缓冲在 MySQL 表里（写放大与 DB 争用） | **缓冲在 broker，与应用 DB 隔离** | 同 C |
| 按容量消费 | 无（只能限流拒绝） | 有（批次大小 = 并发上限） | **有（prefetch 是天然语义）** | 有（需自己控） |
| 延迟重试 / DLQ | 无 | 自己实现 | **DLX + TTL 现成，且有管理台** | 重试 topic + 外部调度 |
| 回放 | 无 | 按 id 重放 | 重新 publish | **重置 offset（唯一真独有）** |
| 运维成本 | 最低 | 低（一张表 + 一个 worker） | 中（多一个有状态组件） | 高（分区、再平衡、容量规划） |
| 适合你的理由 | — | 正确性先到位 | **突发与运维工具** | 无对应需求 |

### 2.3 为什么是 RabbitMQ 而不是 Kafka

- **单条确认**：RabbitMQ 的 ack 与你的"一个一个消费、失败单条重试"完全同构；Kafka 的 offset 是批量语义，你自己重试单条就得自己维护 offset 与重试主题，反而更复杂。
- **背压是服务端语义**：`basic.qos(prefetch_count)` 让 broker 只推 N 条，你要的"按系统容量消费"是它的原生行为。Kafka 是拉模型，背压要自己写。
- **延迟重试**：DLX + 每队列 TTL 是成熟做法；Kafka 没有延迟队列，必须外挂调度器。
- **运维**：一个有管理 UI、能看队列深度和死信的组件，对这个团队比一个日志系统更有用。日志式存储的价值在于回放与多消费组，而你现在只有一个消费方。
- **结论**：Kafka 适配器**现在不写**（YAGNI），但端口契约要保证它以后能接（见 §8）。

### 2.4 分阶段与触发阈值

| 阶段 | 内容 | 开关 | 进入下一阶段的条件 |
|---|---|---|---|
| **Phase 0** | 异步摄取（202）+ outbox 表 + 收件箱幂等 + 独立 worker 轮询表 + 限流豁免 + 错误分类 + DLQ 表 | `EVENT_BUS_BACKEND=db` | 满足任一：① outbox 积压持续 > 10 分钟且非故障导致；② 观测到 >20/秒持续 60 秒的入站峰值；③ 需要一个以上异构消费方（如评分、审计流） |
| **Phase 1** | relay 从"直接调 handler"改为"publish 到 RabbitMQ"，consumer 独立容器 | `EVENT_BUS_BACKEND=rabbitmq` | 需要长期回放/多消费组时再评估 Kafka |
| **Phase 2** | Kafka 适配器 | — | 明确的多消费组或跨系统订阅需求 |

**关键判断**：Phase 0 已经满足你说的"持久、逐条消费、不丢、按容量背压"。所以 broker 不是正确性的必需品，而是**缓冲与运维的升级**。把这个说清楚，比直接上 MQ 更省钱；也避免把 MQ 当成"上了就不丢"的银弹。

---

## 3. 目标 / 非目标

**目标**

- 机器写入路径（Git provider → 本系统）**不再在请求内跑业务逻辑**，返回 202 + `event_id`。
- 事件落盘先于任何处理；进程在任意点崩溃都不丢。
- 消费侧按固定并发（prefetch）拉取，容量由自己控制，而不是由上游突发决定。
- 重复投递、并发重复、上游重试都收敛成一次业务结果。
- 失败有分类、有退避、有死信、可重放，且可观测。
- 换 broker 不改业务代码；不可用时能降级回 DB 后端。

**非目标**

- 不做 Git provider 原始 webhook 解析（归一化仍在上游适配器）。
- 不替换 `ReviewService`，不重写 upsert。
- 不追求 exactly-once 传输语义（业务层幂等即可）。
- 不把手动编辑评审的 UI 路径改成异步（人需要立即看到结果）。
- 不在本阶段把 release / app-diff / 通知事件并进同一条总线（先只做 PR 事件，端口留通用）。

---

## 4. 拓扑

```
Git provider / 上游适配器
        |  POST /api/v1/reviews/events   (HMAC 或 Bearer)
        v
[API 进程] 校验 schema + 鉴权 + 写 outbox 行  ──> 202 {event_id}
                                   |
                                   | (Phase 0: relay 在 worker 内直接调用 handler)
                                   v
                            [outbox 表]  pending ──> published
                                   |
                         Phase 1: publish (publisher confirm)
                                   v
                             [RabbitMQ]  queue + dead-letter
                                   |  prefetch=N
                                   v
                     [worker 进程] consumer -> handler
                                   v
              ReviewService.upsert_review(...)   (独立 session)
                                   v
        MySQL commit ──> ack；Redis publish(SSE) 已由 upsert 内部完成
```

### D1 — 摄取端点只做校验与落盘，返回 202

新增 `POST /api/v1/reviews/events`，**仅机器调用**（必须 Bearer 或 HMAC，沿用 `require_valid_webhook_signature`，不允许两者皆无）。它做四件事：鉴权、`ReviewCreate` 校验、生成/接收 `event_id`、写 outbox。之后立刻返回：

```json
{ "event_id": "…", "status": "accepted" }
```

HTTP 202 而不是 201：201 语义要求"已创建资源"，此时资源还不存在。

补充 `GET /api/v1/reviews/events/{event_id}` → `{status: accepted|processing|succeeded|failed|dead, review_id?, error?}`，供上游排障。

**为什么单独开路由而不改现有 POST**：现有 `POST /reviews` 同时服务 UI 与机器调用方。UI 需要同步结果（校验错误要立刻回显），把 201 改成 202 会破坏交互。拆开后，两条路径**共用同一个 handler**（见 D3），业务逻辑只有一份。

> 如果上游适配器无法改契约（这是最可能的外部阻力），降级方案 A′：保留 201 同步响应，但在处理**之前**先写 outbox、处理成功后标记完成。收益只有"不丢 + 可重放"，不解决延迟。这是 Phase 0 的可选子集，需要你确认走哪条。

### D2 — relay 从 outbox 搬到 broker（Phase 1）

outbox 表字段（新增 alembic revision，SQLite 兼容）：

```text
id              bigint pk autoincrement
event_id        varchar(64)  unique not null      -- 幂等主键
event_type      varchar(64)  not null             -- review.upserted / review.status_changed / …
payload_version smallint     not null default 1
partition_key   varchar(64)  not null             -- = pull_request_id
payload         json         not null
status          varchar(16)  not null             -- pending / published / dead
attempts        smallint     not null default 0
available_at    datetime     not null             -- 退避调度
published_at    datetime     null
last_error      text         null
created_date    datetime     not null
索引：uk_event_id(event_id)、idx_claim(status, available_at, id)
```

relay 认领逻辑必须方言感知：

- MySQL：`SELECT ... WHERE status='pending' AND available_at<=now() ORDER BY id LIMIT :n FOR UPDATE SKIP LOCKED`
- SQLite（测试）：普通 `SELECT` + 测试内单消费者，不做锁定断言（否则测试锁死在方言差异上）

**普通队列而非 quorum 时可接受；要"不丢"就用 quorum queue**（持久化 + 多数派）。publish 使用 publisher confirm：confirm 成功才把 `status` 置 `published`。**confirm 成功但标记失败会导致重复投递**——这正是消费端幂等的用途，不要试图消除它。

relay 只能有**一个实例**在跑（否则同一 PR 的事件可能乱序投递）。用 Redis 的一个短租约键（`SET NX EX`）或配置上的单副本约束即可，不必引入选主框架。

### D3 — consumer 复用 `ReviewService.upsert_review`

handler 的唯一职责是：取独立 session（`get_db_context`）→ 构造 `ReviewService(metrics_collector=metrics)` → `await upsert_review(payload, db)` → 返回 ack/retry/dead。

不改领域逻辑的理由：upsert 里已经有实体同步、权限授予、缓存失效、SSE 发布、指标；复制一份必然漂移。SSE 走 Redis，跨进程可用，所以 worker 里跑 upsert 与 API 里跑行为一致。

事务边界：`upsert_review` 内部自己 commit（`review_service.py:820`）。因此 **ack 必须在 commit 之后**，不能包在外层事务里——否则 ack 了但回滚就是丢事件。

同步 UI 路径复用：`POST /reviews` 改为调用同一个 handler 并等待其结果（内联消费），这样"事件定义"只有一处。

### D4 — 顺序：按 `pull_request_id` 一致性哈希

upsert 是最后写入者获胜。同一 PR 的事件若乱序（"merged"先于"open"被消费），状态会回退。现状同样没有保证，但异步化会放大窗口。

方案对比：

| 方案 | 并行度 | 代价 |
|---|---|---|
| 单队列 + 单消费者 + prefetch 1 | 无并行，严格全序 | 吞吐最低；按 §2.1 估算其实够用，但浪费 |
| **一致性哈希交换（`x-consistent-hash` on `pull_request_id`）→ N 队列，各 1 消费者** | 跨 PR 并行，PR 内有序 | 需要固定 N（扩缩容会改映射）；队列声明略复杂 |
| 消费端比较事件时间戳做"过期写入丢弃" | 无顺序要求 | 需要 payload 带单调版本；当前 `ReviewCreate` 没有该字段 |

**推荐**：一致性哈希（N=8，prefetch 8）。同时承认残留风险：多 relay 实例或重放会打破 PR 内顺序；重放操作需按 PR 维度串行执行。

---

## 5. 投递语义与幂等

### D5 — at-least-once + 收件箱表

- 传输层只保证至少一次（confirm/ack 都可能重复）。
- 业务幂等靠**收件箱表** `processed_event(event_id varchar(64) primary key, event_type, processed_at, result)`：handler 的第一步是用独立事务 `INSERT` 该 `event_id`；主键冲突即说明已处理过 → 直接 ack，不重复执行业务。
- 如果先插收件箱、后执行业务且业务失败，需要回滚/删除该行，否则重试会被吞掉。因此顺序为：**业务成功 → 写收件箱 → ack**；重试时以"业务本身幂等"兜底（见 D7）。收件箱在这里主要承担"重复事件不重复触发副作用（SSE、指标、通知）"。

### D6 — 三层去重键

| 层 | 键 | 作用 |
|---|---|---|
| 事件层 | `event_id`（优先取上游 `X-Event-Id`，缺失则 UUID4） | 同一事件多次投递只处理一次 |
| 业务层 | `(project_key, repository_slug, pull_request_id, source_filename)` | 上游重发/重放收敛到同一条 PR 记录 |
| 副作用层 | `(event_id, side_effect)` | 防止重试重复发通知/SSE |

### D7 — `ReviewAlreadyExistsException` 是成功

并发重复或"上次其实已写入但 ack 丢了"都会命中它。consumer 必须捕获后返回 **ack**，并且**不要**再写失败原始记录、不要发管理员告警（`review_service.py:871-899` 那条路径在消费端要绕开）。否则一次正常重投会污染告警通道，运维会开始忽略告警。

### D8 — `uq_pr_id_file` 的 NULL 漏洞（可选修正，独立 change）

唯一键包含可空 `source_filename`（`src/models/pull_request.py:106-115`），MySQL 下 NULL 不参与去重 → 同一 PR 的"整体评审"行可被并发插入两次。

- 本设计**不依赖**修它（幂等由 D5/D7 承担）。
- 若要修：MySQL 8.0.13+ 可用生成列 `source_filename_key = COALESCE(source_filename,'')` 上加唯一键；SQLite 测试需同步。属独立 migration，风险与本次改造解耦，建议单独立项。

---

## 6. 背压与容量控制

### D9 — prefetch 就是"按系统容量消费"

`prefetch = 并发处理数 × 1~2`。它同时是：吞吐上限、内存上限、对 provider 的并发上限。消费慢时消息留在 broker，**不在 worker 内存里堆**——这就是你要的可控性。

worker 并发与 DB 连接池要一起算：单 worker `prefetch=8` 意味着最多 8 个 session；连接池大小的配置必须 ≥ 该值，否则自己把自己阻塞。这是上线时最容易踩的坑。

### D10 — 队列上限与"拒绝"而非"丢弃"

既要"不丢"又要"不无界"，两者只能这样调和：

- 队列设 `x-max-length` + `x-overflow=reject-publish`：**拒绝新消息**而不是丢最旧的。
- 与 outbox 配合：publish 被拒 → 该行保持 `pending`，退避后重试。**消息仍在 MySQL 里**，不丢。
- 摄取端设水位：outbox `pending` 超过 `EVENT_BUS_INGEST_BACKLOG_LIMIT` → 摄取返回 **503 + Retry-After**。这是"对上游施加背压"，让上游重试，而不是我们丢。

明确一条原则：**任何路径都不允许 drop 事件来换取"看起来正常"**。宁可 503。

### D11 — 限流豁免与独立配额

当前限流键是 `rate_limit:{client_ip}`（`middleware.py:139`），默认 1000/60s，对"全部 webhook 共用一个出口 IP"的部署就是 16.7/秒的硬顶。

- 摄取路径加入 `RATE_LIMIT_EXEMPT_PATHS`，改由摄取端自己的准入控制（令牌桶按共享密钥 / 项目维度）限流。
- 豁免必须有边界：不能豁免整个 `/api/v1/reviews`，只豁免新路由。

---

## 7. 失败处理

错误分类（决定 ack/retry/dead）：

| 类别 | 例子 | 处置 |
|---|---|---|
| 永久 | schema 校验失败、项目/用户不存在、鉴权失败 | **dead**，不重试（重试一万次也不会好） |
| 已成功 | `ReviewAlreadyExistsException`、主键冲突 | **ack** |
| 暂时 | DB 死锁/连接断、provider 超时、Redis 抖动 | **retry**（退避） |
| 未知 | 未预期异常 | **retry** 有限次，之后 dead + 告警 |

重试梯度：30s / 2min / 10min / 1h / 6h，最多 `EVENT_BUS_MAX_ATTEMPTS=5` 次 → dead。

RabbitMQ 实现：`attempts` 从消息 header 读，重试时 republish 到延迟队列（每档一个 TTL 队列，DLX 指回主队列），超过上限进 `review_events.dlq`。**退避策略由我们的代码算并写进 header**，不用 broker 的"无限 requeue"（会阻塞队头、也看不出重试了几次）。

死信与重放：

- DLQ 有消费方（只记录 + 指标），不做自动重放。
- 重放接口 `POST /api/v1/reviews/events/{event_id}/replay`（`system_admin`，`require_permission`）：把 dead 事件重置为 pending / 重新 publish。
- 与现有 `POST /api/v1/reviews/validation/retry/{raw_record_id}`（`reviews.py:3047`）是**两套**机制，不要合并：后者是"进入 upsert 之后失败"的人工重试，前者是"根本没进业务"的重投。文档里要把两者的适用边界写清楚，否则运维会挑错工具。

---

## 8. 抽象层：端口 + 适配器

### D12 — 只抽象三个动作

broker 的差异集中在"路由/确认/延迟重试"，因此**不要**把 exchange、routing key、consumer group 泄漏到业务层。

```python
class EventBus(Protocol):
    async def publish(self, envelope: EventEnvelope, *, delay: timedelta | None = None) -> None: ...
    async def run_consumer(
        self,
        queue: str,
        handler: Callable[[EventEnvelope], Awaitable[Outcome]],  # "ack" | "retry" | "dead"
        *,
        prefetch: int,
    ) -> None: ...
    async def close(self) -> None: ...
```

`delay` 是唯一"有野心"的方法：DB 后端映射成 `available_at`，RabbitMQ 映射成 TTL 队列，Kafka 适配器则必须自己用调度器模拟。**把延迟重试放在这一层，是保证 Kafka 可接的关键**；如果把它下放成 DLX 细节，Kafka 适配器就永远写不出来。

### D13 — 事件信封（broker 无关）

```python
@dataclass(frozen=True)
class EventEnvelope:
    event_id: str          # 幂等主键
    event_type: str        # review.upserted | review.status_changed
    version: int           # payload schema 版本，消费端可拒绝未知版本
    occurred_at: datetime  # UTC，用于延迟观测
    partition_key: str     # pull_request_id
    payload: dict          # 归一化后的 ReviewCreate
    attempts: int = 0
```

版本号必须有：消费端与生产端会不同步发布（worker 与 api 各自滚动重启），没有版本号就只能靠祈祷。

### D14 — 适配器与能力映射

| 能力 | `db`（Phase 0） | `rabbitmq` | `kafka`（未实现） |
|---|---|---|---|
| 单条确认 | 行状态 | `basic.ack` | offset commit（批量语义） |
| 背压 | 每批条数 | `basic.qos` | 消费速率自控 |
| 延迟重试 | `available_at` | TTL 队列 + DLX | 需外挂调度 |
| 死信 | `status='dead'` | DLQ 队列 | DLT topic |
| PR 内顺序 | `ORDER BY id` + 单 relay | 一致性哈希交换 | 分区键 |
| 回放 | 按 event_id 重投 | 重新 publish | 重置 offset |

代码结构：`src/services/event_bus/port.py`、`db_adapter.py`、`rabbitmq_adapter.py`、`memory_adapter.py`（测试用）。工厂 `get_event_bus()` 按 `EVENT_BUS_BACKEND` 返回实例，与 `get_git_provider()` 同一种风格。

### D15 — 三者都必须支持同一套行为测试

`tests/` 里对 `EventBus` 契约写一组参数化测试（memory + db；RabbitMQ 用 docker 标记跳过），断言：重复 publish 只被处理一次、handler 抛异常会 retry、超次数进 dead、`delay` 生效。否则"换 broker 只是配置"这句话无法验证。

---

## 9. 配置面

| 变量 | 默认 | 说明 |
|---|---|---|
| `EVENT_BUS_ENABLED` | `false` | 总开关；关闭时新摄取路由 404/503，旧路径不变 |
| `EVENT_BUS_BACKEND` | `db` | `db` / `rabbitmq` |
| `EVENT_BUS_URL` | — | `amqp://…`，仅 rabbitmq 后端 |
| `EVENT_BUS_QUEUE` | `review.events` | 主队列 |
| `EVENT_BUS_DLQ` | `review.events.dlq` | 死信队列 |
| `EVENT_BUS_PREFETCH` | `8` | 单 worker 并发上限 |
| `EVENT_BUS_MAX_ATTEMPTS` | `5` | 超过进 dead |
| `EVENT_BUS_RELAY_BATCH` | `100` | outbox 每批认领数 |
| `EVENT_BUS_RELAY_INTERVAL_MS` | `500` | 空闲轮询间隔（含退避） |
| `EVENT_BUS_INGEST_BACKLOG_LIMIT` | `20000` | 超水位摄取返回 503 |
| `EVENT_BUS_RETENTION_DAYS` | `7` | published/dead 行清理 |
| `RATE_LIMIT_EXEMPT_PATHS` | `""` | 逗号分隔，含 `/api/v1/reviews/events` |

按项目规则：新增 `Settings` 字段必须同 commit 补 `.env.example` 同名条目。`TASK_QUEUE_ENABLED` / `MAX_RETRIES` 两个占位符建议在 Phase 0 一并删除或改名复用，避免"两套队列词汇"。

---

## 10. 观测

指标（复用 `MetricsCollector`，注意全局 REGISTRY 重复注册的历史坑）：

| 指标 | 类型 | 用途 |
|---|---|---|
| `event_bus_ingest_total{result}` | counter | 202 / 422 / 401 / 503 |
| `event_bus_outbox_backlog` | gauge | 水位与 503 触发依据 |
| `event_bus_published_total{result}` | counter | confirm 成功/失败 |
| `event_bus_consumed_total{event_type,outcome}` | counter | ack / retry / dead |
| `event_bus_latency_seconds{event_type}` | histogram | `now - occurred_at`，端到端延迟 |
| `event_bus_retry_total{attempt}` | counter | 重试分布 |
| `event_bus_dead_total{reason}` | counter | 永久失败 |

告警：backlog 持续 10 分钟不降；dead 5 分钟内增长；消费延迟 P95 > 60s；队列深度单调上升。

日志：`get_logger` + `extra={event_id, pull_request_id, project_key, attempt, outcome}`，一个事件从摄取到 ack 用 `event_id` 串起来。

健康检查：`/api/health/ready` **不得**依赖 broker（否则 RabbitMQ 一抖，整个 API 从负载均衡摘掉，连读都不可用）；worker 自带 `/healthz`，broker 断开时 ready=false。

---

## 11. 部署

- 新增 `worker` 服务：同一镜像，不同入口 `uv run python -m src.worker.event_consumer`，依赖 mysql/redis/(rabbitmq)，不接 nginx。
- API 继续 `--workers 4`，但**不跑 consumer**。理由：4 个进程会各自认领消息，顺序与"按容量消费"都失效。
- `rabbitmq:3.13-management`，quorum queue，独立 volume，内存/磁盘上限显式配置（默认值对小机器偏乐观）。
- relay 单实例：`worker` 扩到 2 副本时，relay 必须靠 Redis 租约互斥，consumer 可以多副本。
- 滚动发布顺序：先加 outbox 表与摄取路由（旧路径照常）→ 再启 worker 消费 → 最后切上游到新路由。**任何一步都能停在那里**。

回滚：

1. 上游切回旧 `POST /reviews`（同镜像，无 schema 依赖）。
2. `EVENT_BUS_BACKEND=db`（broker 故障时不阻塞业务）。
3. `EVENT_BUS_ENABLED=false`（新路由下线，outbox 停止写入；积压行保留待恢复）。

---

## 12. 与 `add-notification-gateway` 的关系

该 change 已经选了"DB outbox + 进程内 worker + `SKIP LOCKED`，不引入 broker"，并在 design 里留了逃生口（`design.md:56-66`、`:150`）。

本次设计**不推翻它**，但要注意两点：

1. **共用端口，不共用表**。通知投递与 PR 入站是两条不同队列（语义、重试策略、保留期都不同）。共用 `EventBus` 契约是对的，共用一张 outbox 会让两边的清理策略互相干扰。
2. 如果 Phase 1 落地，`add-notification-gateway` 的 outbox 可以不改；将来想切 broker 时，它的 design 里那句"同一批行可以由外部 worker 消费"正好是接入点。不要在本次一并改它。

---

## 13. 风险与取舍

- **上游契约在别人手里**。202 需要上游适配器配合；不配合就只能走 D1 的降级方案 A′（不丢但依旧慢）。这是本项目最大的外部依赖，必须先确认。
- **失败可见性从 HTTP 500 转移到 DLQ**。今天上游收到 500 会自己重试；异步化后上游收到 202 就认为完成，失败只出现在 DLQ 与告警里。**必须配套运维流程**（谁看 DLQ、多久一次、重放权限给谁），否则"不丢"会变成"静默失败"。这是真实的运营成本，不是技术细节。
- **写后读不一致**。UI 路径保持同步，所以人不受影响；机器路径本来不读回。若将来有机器回读，需要 status 轮询。
- **PR 内顺序**依赖单 relay + 一致性哈希；重放与多 relay 会破坏它，需要按 PR 串行重放。
- **多一个有状态组件**。RabbitMQ 有磁盘、有内存上限、要备份策略。用 quorum queue 减少单点，但不消除运维负担。
- **outbox 表增长**。`published` 行按保留期清理；`dead` 行要人工处理，不能自动删。
- **`pull_request_review_raw` 保留现状**，与 outbox 并存会让人困惑。文档里必须写清：raw = 业务失败的人工重试面；outbox = 投递失败/未处理的事件面。
- **不要把它做成"事件溯源"**。这不是审计日志，只是可靠传递。一旦有人开始拿它当业务历史，schema 就会僵化。

---

## 14. 需要你决策的点

1. **上游能否改契约**（202 + 可选 `X-Event-Id`）？不能的话，接受 A′ 的收益缩水吗？
2. **接受新增一个 `worker` 容器**吗？（否则 Phase 0 只能在 API 进程里跑消费者，仍可用，但顺序与容量控制会退化）
3. **Phase 0 先做，还是直接 Phase 1**？我建议按 §2.4 的阈值走，不凭感觉上 MQ。
4. **是否允许新增两张表**（`review_event_outbox`、`processed_event`）+ 一个 alembic revision？
5. **是否需要 PR 内严格顺序**？需要就接受一致性哈希的固定分片数。
6. **事件范围**：只 PR 评审事件，还是预留 release/app-diff/通知？

确认后我可以把它转成 OpenSpec change（proposal + design + tasks），或先做 Phase 0 的最小实现清单。
