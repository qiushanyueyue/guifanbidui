# 当前事实快照

- snapshot_id: `2026-10-31-negative-cache-deployed`
- as_of: `2026-10-31T09:19:27+08:00`
- verification: `production_code_deployed_and_domain_verified; live_data_quality_degraded`
- scope: `qiushanyueyue/guifanbidui` 与 `https://guifan.108923.xyz`
- evidence_policy: 当前代码/测试和当日只读生产检查分开记录；新证据替代旧数量和部署快照，历史保留在 HISTORY.md。

## 2026-12-05 定时同步恢复及建标补证

- as_of: `2026-12-05T20:10:00+08:00`
- verification: `production_readonly_verified; fallback_tested_locally_not_yet_deployed`
- GitHub 邮箱验证后，手动 [run 47517676266](https://github.com/qiushanyueyue/guifanbidui/actions/runs/47517676266) 已进入增量核验，不能以此代替下一次自然调度或发布验收。
- 11 月 27 日批次 [run 45985814424](https://github.com/qiushanyueyue/guifanbidui/actions/runs/45985814424) 的 14 条真实未命中包含 12 条建标。12 月 5 日线上只读基线为 1872 条、111 条 unknown（5.93%），服务与数据库正常，数据健康降级。
- 补证仅用于日/周 unknown 轮转，在工标网正常返回但无精确命中之后，按审查过的建标编号与固定详情地址查询国家数字标准馆。主记录编号、名称及明示状态均匹配才接受。馆藏来源单独落为 ndls，不记为发布机构、工标网命中或整本替代关系；无来源或真故障继续失败。每批最多补查 6 条已登记且仍未知的候选，不改变当前排序游标、失败比例阈值或发布关系质量门。
- 项目代码仍用 csres 批次标签兼容质量检查，日志独立打印 ndls_verified 与补充候选数；成功回填计算为真实有证据的核验。初始允许列表不是建标目录全集。若生产仍有其他无覆盖记录，保持未知并逐条找证据。

## 2026-12-05 查新展示与新增发现候选

- verification: `local_candidate_not_deployed`
- 用户确认当前库内条目均为人工确认收录；这和联网核实状态是两件事。编号/名称一致仍显示一致，只有工标网提供明示状态证据才用常规绿；其余用浅绿并写明仅供参考。只保留简短核验来源；未取得外部状态不改成现行。
- 工标网[最新入库标准](http://www.csres.com/new/input/1.html)实际返回可读列表。新增发现是独立任务，默认只读预览。写入需显式启用，限制分页和详情量，比对详情编号、名称和明示状态；已入库编号交给原复核流程，日期与标示冲突则跳过。暂存之后沿用原发布质量门，不从清单猜测废止/替代关系。光有「最新入库」日期不表示标准现行或刚发布。

- 规范申请收录为本地候选：去重、有界后台核验、私有人工队列；工标网优先，已登记馆藏补充，人工确认身份不自动产生现行状态。开关、部署与所有者通知未启用。

- 核验覆盖页脚按已公开、明示状态的来源记录统计，各站及全站分别去重，缺证与冲突单列；日期来自实际核验观察而非发布时间。

## 2026-12-06 查新图例与详情展示

- verification: `local_change_not_yet_deployed`
- 两种绿色是编号、名称完全一致后的核验来源分层，不代替规范状态。查询冲突不使用绿色。
- 详情优先显示现有发布、实施、废止日期、已校验的整本替代关系；空字段和空区块隐藏。GB 50763-2012 补充的元数据绑定工标网同编号原页，不改变规范状态、关系或核验时间。

## 2026-12-06 全库详情首批

- verification: `local_only_not_yet_deployed`
- 通过只读库存识别缺项；以现行发布库或归档 seed 为输入，二者不能混用。未注册工标网详情的条目进入其他目录／发布公告核对，不能以缺少链接判定标准失效。
- 第一批工程常用规范已核实可补字段。详情补充与核验来源状态隔离；自动轮转未启用。

## 2026-12-06 来源图例与异常操作复查

- verification: `local_candidate_not_deployed`
- 未命中、来源不可用与候选歧义分别提示；不重复显示后端重试文案。真实请求失败且输入编号时，允许一次行内查新。说明区按来源和结果分组，标签无外框。

## 2026-12-06 详情资料独立表

- verification: `local_candidate_not_deployed`
- 详情优先读取独立资料表，保存英文名、发布部门、日期、出版社、页数与经过核对的简称或简介等来源字段，不改查新结论和来源核验时间。
- 入库前可预览增量；可单独核对并导入新批次。自动资料任务默认关闭，未验证公网数据库结果。

## 仓库与部署

- as_of: `2026-10-31T09:19:27+08:00`
- verification: `production_code_deployed_and_domain_verified`
- evidence: GitHub PR/CI/API、Vercel commit status、正式域名只读 API 与真实规范核验。

- [PR #7](https://github.com/qiushanyueyue/guifanbidui/pull/7) 合并为 `c6ae788ae44b4c9a5e8632a1d8c23eba8b660501`；随后 [PR #8](https://github.com/qiushanyueyue/guifanbidui/pull/8) 合并，最终 `main` 为 `6e535f9defee4a476387b5eacbdb26595fa67e8b`。
- 最终 `main` 的 push CI `40108281983` 中 backend/frontend/postgres-smoke 全部通过；PR #8 同步最新 `main` 后 8 项 CI/Vercel 检查也全部通过。
- [PR #10](https://github.com/qiushanyueyue/guifanbidui/pull/10) 的功能提交为 `20e94da7091f005b05e53f6dc10c9f70bd399bf9`；main push CI `41154546399` 的 backend/frontend/postgres-smoke 全部通过。
- 功能提交的 Vercel 生产部署为 `dpl_6SGVU6u8BaxNBipY4hAVU8Bbehhr`、状态 `READY`；正式域名验收时别名已指向该部署，首页及本次验收的四个 API 均返回 HTTP 200。
- [PR #11](https://github.com/qiushanyueyue/guifanbidui/pull/11) 随后合并为文档提交 `main@1e79fdc5dc03a0db14bf44363d63492b9b4b943c`，其 main CI `41155007592` 通过，Vercel 文档部署 `dpl_Fc9pGAgvjfByb5mpnvzwRyHFama5` 为 `READY`。后续仅文档提交可能继续推进 `main` 和 Vercel 部署 ID，但不改变 `20e94da` 的运行代码。
- main继续要求三项必过检查、严格最新分支和管理员约束，禁止force-push/删除；CI通过不表示来源批次健康。

## 数据快照

- as_of: `2026-11-11T23:30:00+08:00`
- verification: `production_readonly_verified`
- evidence: 公网 `/api/stats`、`/api/health`，逐条读取 `/api/standards/{id}` 全量扫描（1865 条）；120 条 unknown 逐条对照生产同号记录与 CSRES 实时搜索（只读，未写生产）。

- 公开总数1865；1513 current、23 upcoming、209 abolished、120 unknown（6.43%）、0 conflict；data 仍为 degraded（阈值 5%）。
- 120 条 unknown 全部 `unverified`，116 条来自搜建筑目录、4 条来自 Excel 目录，证据只有无状态的搜建筑行。原因分布：39 条为已确定记录的重复行（18 条缺版次、21 条 GB 与 GB/T）；约 30 条 CSRES 有结果但匹配失败（14 条两位年份、7 条名称注记/错字触发 `name_conflict`、其余为前缀变体与省级编号解析断裂）；49 条 CSRES 查无（20 条 CCC/CNC 认证实施规则、12 条“建标”、11 条地方标准及 RFJ/JTS/DD/SPM 等）。
- 修复见 [ADR-0009](decisions/ADR-0009-statusless-duplicate-folding.md)（已实现、测试通过、未部署）；离线重放预计 unknown 降至约 53 条（≈2.9%），以部署后定时发布结果为准。

## 当前行为不变量

- as_of: `2026-10-03T18:09:54+08:00`
- verification: `tested`
- evidence: 后端契约/回归测试与当日公网抽样。

- `/api/search` 与 `/api/standards/search` 继续以数据库查询为主；`/api/v1/verify` 已在生产持久数据库中对过期、异常或漏收记录执行有界联网复核。
- 本地解析支持无空格编号、全角括号、同行连续规范、版次、`RFJ`、`建标`、`DB/T` 与 `22G101-1`。
- DeepSeek 默认模型为 `deepseek-v4-flash`；仅在 `ENABLE_REMOTE_EXTRACTION=true`、服务端 Secret 存在且本地零提取时调用。
- 远程响应会过滤畸形编号；远程失败安全降级为空。
- WorkBuddy 只读接口不应接收图纸、完整设计说明或内部资料。
- 2026-10-24 PR #8（`fd51ead`，已随 `main@6e535f9` 部署）：匹配先核编号族/名称身份再给状态；公开 `/api/sync/status` 不含 `error_message`；搜索转义 LIKE 通配符；前端不再用无判定的模糊搜索兜底 verify 未找到。正式 `/api/sync/status` 已实测不含该字段。
- 2026-10-24 PR #7/#8（已部署）：`/api/v1/verify` 每次请求共享默认8秒联网预算且查询时不重试；`live_lookup_attempts` 负缓存使同一编号/名称24小时内不重复联网，不刷新核验时间；前端20秒请求超时并丢弃过期轮次结果。见 [ADR-0006](decisions/ADR-0006-live-lookup-budget-and-negative-cache.md)。
- 2026-10-31 PR #10（已部署）：来源成功但数据库持久化异常或返回空记录时，不把本轮尝试记录为 `found`，下一请求仍可联网重试；每次写负缓存时同事务清理重试窗口外的行，并用 `attempted_at` 索引约束清理成本。

## 2026-10-31 负缓存一致性与清理修正

- as_of: `2026-10-31T09:19:27+08:00`
- verification: `deployed_and_production_verified`
- evidence: PR #10、main CI、Vercel Production/READY、正式域名；本地后端全量`204 passed`；隔离 SQLite 迁移两次；旧表缺索引升级路径实测补齐索引。

- 查询时发现或复核得到来源结果后，只有该结果成功写入持久数据库才记录 `found`。持久化抛错或返回空结果时，本轮不写尝试记录，下一请求可以重试。
- 每次记录尝试时，在同一事务内删除早于 `LIVE_LOOKUP_RETRY_HOURS` 窗口的旧行；`attempted_at` 新增索引，迁移脚本可对已有表补建。
- 当前生产运行代码由功能提交 `20e94da` 引入；该提交已包含上述修正。正式域名对已知规范返回 HTTP 200 且约1.89秒；全新不存在编号第一次约5.40秒，第二次约2.27秒，重复请求未再耗完联网预算。

## 验证基线

- as_of: `2026-10-24T23:45:47+08:00`
- verification: `tested_local_and_github_ci`
- evidence: 后端 pytest、前端 node tests/ESLint/Vite build、隔离 SQLite/PostgreSQL、最终 main CI。

- 2026-10-31 负缓存修正后完整后端 204 项通过；此前前端 18 项、ESLint、Vite build 通过，本轮未改前端。
- 隔离 SQLite 迁移连续两次通过；仓库 seed 的黄金案例 50/50，禁用联网复核。
- 目录审计 8 项通过，测试使用归档 raw_value 重建临时 Excel。原 7 项 FileNotFoundError 来自过时个人路径，不是业务回归。
- 最终 main CI `41154546399` 的 backend/frontend/postgres-smoke 全部通过；PostgreSQL 迁移与 smoke 实际通过。

## 2026-10-03 生产回归

- verification: `production_verified`
- evidence: Vercel deployment metadata、公网只读 API、实际浏览器提取并查新、部署限定 error/fatal 日志。

- 普通搜索 `GB 50010-2010` 和 `GB/T 50010-2010` 均返回同一条 GB/T 50010-2010（2024年版）；GB 50016-2014（2018年版）仍准确命中2018版；GB 50009-2012 返回无错误版次的原始版本。
- health 顶层 status/database=ok；data=degraded，unknown_rate=0.6638、latest_sync_failure_rate=1.0，reasons 包含 high_unknown_rate/unhealthy_latest_sync；服务与数据质量不再混淆。
- 页面输入 GB 50009/50010/50011 三条后，完全一致 1、属性修正 2、未找到 0；两条修正仍提示采用 GB/T 与2024年版，没有把 alias 冒充完全一致。
- 浏览器 error/warn 为0；功能部署限定的验收10分钟窗口无 error/fatal 日志，不能推广为长期无错误。

## 2026-11-11 来源失败与多候选语义

- as_of: `2026-11-11T13:01:17+08:00`
- verification: `production_code_deployed_and_api_verified`
- evidence: PR #15（`155ab0b`）、PR #16（`2cabd8e`）main CI 与 Vercel Production；公网 `/api/v1/verify` 抽测。

- `/api/v1/verify` 区分 `source_unavailable`、`ambiguous`、`code_incomplete`、`version_unconfirmed`；来源失败只负缓存 30 分钟；给了编号时先查引用编号，名称命中只作 `code_mismatch` 兜底；查询时预算 15 秒、前端 30 秒。见 [ADR-0008](decisions/ADR-0008-source-failure-and-ambiguity-semantics.md)。
- 部署前写入的 `miss` 负缓存可能实为来源失败，2026-11-12 前自然过期。

## 2026-11-11 发布质量门运行状态

- as_of: `2026-11-11T14:27:28+08:00`
- verification: `production_workflow_and_api_verified`
- evidence: standards-daily run 42971211628（手动触发，`publication=committed`）；公网 `/api/stats`、`/api/health`。

- 关系方向修复（PR #18，`1e5c058`）上线后定时发布恢复，2026-10-31 起积压的证据已发布。
- 公开 1865 条：1513 current、23 upcoming、209 abolished、120 unknown；unknown_rate 0.0643，data 仍为 degraded（阈值 5%）。未解决隔离记录 910 条。

## 当前风险与未验证项

- as_of: `2026-10-24T23:45:47+08:00`
- verification: `mixed`
- evidence: 最终 main CI、生产只读 API、代码审查。

- 386条unknown仍需来源治理，不能直接转为current；公开健康状态仍为 `degraded`。
- 官方适配器仍是解析框架；本轮不宣称 MOHURD/SAMR/OpenStd 已连通。
- `RFJ 02-2009`、`DB/T 29-176-2016`、`DB 29-20-2017`、`GB 50046-2018` 仍需更多来源证据。
- 2026-10-24：查询时联网预算与负缓存已随 PR #7/#8 部署；新表 `live_lookup_attempts` 由 `create_all`/`migrate_v2.py` 增量创建。
- 2026-10-24实测：CSRES 详情页单次12–20秒、搜索页约3秒。查询时复核已部署为搜索页优先、有剩余预算才查详情页，同批记录1.4–3.0秒完成；搜建筑“真人验证”页按自动化取证不可用处理。人工可在浏览器处理验证，但当前服务端不会复用该人工浏览器会话，因此该来源本次不贡献证据，也不会阻断数据库查询或其他来源比对。
- 2026-10-31代码审查残留：查询预算不是严格的墙钟总时限。负缓存误记 `found` 与尝试表过期清理已随 PR #10 部署并通过正式域名查询验证。

## 2026-10-24 公开历史凭据风险

- as_of: `2026-10-24T23:35:36+08:00`
- verification: `reachable_git_history_scanned; public_repository_confirmed`
- evidence: 本地扫描当前工作树、全部可达 Git blob 和提交消息；GitHub 仓库公开，Secret Scanning 未启用。

- 当前工作树、`origin/main` 和 PR #7/#8 当前树未检出密钥候选；没有跟踪 `.env`、私钥或凭据文件。
- 公共 Git 历史中存在一处 `backend/ocr_standards.py` 的硬编码 DeepSeek 风格密钥候选，位于初始提交 `58bdaf7` 和后续历史 `2ae84f0`；当前文件已不再包含该值。未调用第三方接口验证有效性，必须按已泄露凭据处理。
- GitHub 历史无法靠删除当前文件消除；需要先在 DeepSeek 侧禁用并轮换相关凭据，再通过受控历史清理流程删除所有分支中的旧 blob，并复查缓存、派生仓库和公开引用。

## 当前查新判定策略

- 主查询顺序及隐私边界维持 ADR-0003；普通搜索只读取数据库。
- 第一批新增共用 GB↔GB/T 身份查询，显式版次优先，引用属性修正继续由 matcher 负责。
- 数据健康、批次失败率、CI 隔离与阈值语义见 [ADR-0004](decisions/ADR-0004-sync-health-and-ci.md)。
- `/api/health` 原 status/database/last_sync/sources 字段保持，新 data 区分覆盖率和同步异常；不把服务可用等同于全库核验。

## 下一次任务首先复核

1. GitHub CI 与 main 当前提交、Vercel 域名对应部署。
2. 公网普通搜索的 GB/GB-T 与版次行为、data health。
3. 本次来源批次、替代关系异常与当前 unknown 数量。

## 2026-10-03 CSRES 来源与复核调度修复

- as_of: `2026-10-03T18:45:23+08:00`
- verification: `tested_local_and_live_source_reads`
- evidence: [公开来源7项直连抽查](../../artifacts/csres_source_probe_20261003.json)、真实元数据 fixture、来源/批次/轮转回归；部署与自然生产批次验收另行区分。

- GB 50009、GB 50010→GB/T 50010（2024年版）、GB 50016（2018年版）、废止的 GB 50010-2002、中文名称查询均取得正确搜索与详情；GB 51400-2020、建标143-2010明确零结果，不再 ParseError。仅公开元数据直连读取，不修改生产数据库。
- 建标 query 的 UTF-8 请求在 CSRES 被显示为乱码；gb18030 请求后中文正确，但抽查建标143仍未命中。响应的 GBK 解码在样本中正常，不混淆请求编码与响应解码。
- 全字段表头映射、完整身份最低门槛、正常空页/限流/验证页区分、搜索与详情身份一致性检查已实现；单源明确状态策略保持。
- 本轮完整后端176项通过，204个既有 datetime.utcnow 弃用警告（新增轮转测试增加调用次数）；未修改前端。
- 日/周 unknown-only 改为独立稳定编号游标轮转，失败也推进；月度进度独立，显式核验不移动自动游标。队列减少和末尾回绕有回归覆盖。
- CSRES 主覆盖、搜建筑辅助、官方公告权威事件补充见 [ADR-0005](decisions/ADR-0005-csres-coverage-and-verification-rotation.md)。新规范目录发现与官方适配器仍为后续工作；本轮不接入模型；三条关系原文已由当前公开CSRES页逐条证实并修复解析，生产边仍待下次发布重建。

- 证据时间修正：重建发布使用明确状态来源的真实观察时间，不再用重建时间伪造新鲜度；双源核验取两源各自最近观察中的较早时间，官方只取官方证据时间。成功重新抓取相同内容与在线复核才刷新观察时间，来源表随之同步；失败/未命中保留历史结论且不刷新核验时间。

## 2026-10-03 三条强条通知误解析关系

- as_of: `2026-10-03T18:52:58+08:00`
- verification: `production_readonly_and_live_source_verified; parser_and_pipeline_tested`
- evidence: [当前三条CSRES原文](../../artifacts/csres_relation_probe_20261003.json)、[已有生产关系图只读重算](../../artifacts/csres_relation_reparse_20261003.json)。
- 三条源规范为 JGJ 255-2012、JGJ 116-2009、CJJ 140-2010。CSRES原文以分号连接多个通用规范后共同引出“实施之日起，相关强制性条文废止”。旧parser先切分号，丢掉含“强制性”的后段，却把前段触发规范当作整本替代，产生3条反向年代边。当前公开源与生产保存原文一致。
- 已在切分号前移除完整条文通知；JGJ116的真正“替代JGJ116-1998”仍保留。3项原文解析和3项V2发布回归通过，强条状态仍为partially_repealed，未把规范整体改为废止。
- 只读重算已有生产派生关系图可移除三条假边，反向年代问题归零；这是既有图重算，不是完整生产发布验收。没有手工删除生产边、修改关系质量门或重跑批量同步。现有发布流程下次重建派生边时使用修复后的parser，实际发布结果待核验。

## 2026-10-03 CSRES 修复生产代码验收

- as_of: `2026-10-03T19:01:58+08:00`
- verification: `production_code_verified; natural_sync_pending`
- evidence: PR #3/main CI、生产 deployment metadata、公网 `/api/health`、`/api/stats`、三项普通搜索；部署限定 error/fatal 日志。
- 新部署公开服务 status/database=ok；数据仍为1743条、549 current、37 abolished、1157 unknown，data=degraded、最近失败率1.0。这是旧生产批次证据，未伪称本轮已恢复数据管线健康。
- GB 50010 与 GB/T 50010 普通搜索均命中相同2024年版；GB 50016显式2018版准确命中，未引发来源抓取或生产写入。
- 功能部署限定验收10分钟查询窗口没有 error/fatal 日志；不推广为长期无错误。
- 下一自然日批计划为2026-10-04北京时间10:17（GitHub调度可能延迟）；待核验真实抓取分类、队列推进、派生关系重建与质量门。没有手工删除旧关系、重跑同步或降低质量门。
- 7项公开来源搜索/详情和3条公开关系原文抽查通过，完整后端176项通过；抽样不证明全库完备。官方公告适配器和独立新规范发现仍未接通，本批无需大模型。

## 2026-10-04 批量查新速度优化

- as_of: `2026-10-04T23:34:39+08:00`
- verification: `frontend_tested_and_local_browser_verified; live_api_performance_measured`
- evidence: [正式API速度抽测](../../artifacts/lookup_speed_probe_20261004.json)、前端17项测试、ESLint/TypeScript/Vite build、本地五条规范实际流程。
- 根因是App.checkStandards在for循环里逐条await；改成最多4个worker，某条完成即更新原行，并立即取下一条。单条错误由既有checkStandard捕获，不中断其余行；重复编号/不同版次仍使用独立行身份。
- 新增有界并发、慢条目不阻塞其余结果、整批完成等待、空行过滤、重复身份/版次、单条失败继续等行为测试。接口、缓存新鲜期、联网复核、来源判定与认证规则均未改动，未新增依赖。
- 正式API上先确认GB50009/50010/50011为新鲜current，再用相同9次查询比较旧串行与实际新调度：25091ms→8360ms，约3倍；9项canonical_code/match_type签名一致。此单次样本不是端到端页面耗时，也不代表所有网络或过期复核。
- 2026-10-04公开health只读观察：1743条、1151 unknown、csres=partial、最近失败率0.76；新日批已运行，工作流仍失败。此次速度任务不扩展为批次故障治理，不将新生产同步称为已完全健康。
- 上线验收：PR #5/main CI全绿，功能部署Ready且域名对应de2001c；正式页面三条流程1完全一致/2属性修正/0未找到，无浏览器error/warn。部署限定验收10分钟查询窗口没有error/fatal日志，不推广为长期无错误。验收时间2026-10-04T23:40:11+08:00。

## 2026-12-11 查新桌面布局、引用采纳及文件导入

- as_of: `2026-12-11`
- verification: 本地库只读检查及分支回归；生产部署状态以 GitHub/Vercel 对应提交和正式域名为准。
- 合并生产 main 的已发布查新说明、待收录入口、详情资料与样例，不以旧界面覆盖生产。桌面结果表最小宽度 1160px，窄屏保留表内滚动。
- 文件选择与拖放仅在浏览器读取 TXT/Word 正文，文件模式仅识别并发送规范引用；没有可识别编号时不发送原文。此前粘贴入口继续调用服务端提取，并明示该边界。
- 采纳推荐更新同一行后重查。废止替代默认关闭；只采用全量替代方向明确、唯一且能按编号确认现行的后继，不猜测多个或未知后继；Excel 保留原始审查表，开启后另附新版清单。
- Mac 根目录 SQLite 中 V2 有 56 条部分强条废止、0 条非空 amendment；旧表 1 条 amendment，后端旧 SQLite 未含这些字段。显示依据实际字段，不改整本状态。历史 Excel 仅供维护导入及测试，不进入 Vercel 函数配置。
