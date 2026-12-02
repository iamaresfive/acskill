# 输入与交付格式

用 UTF-8 JSON；所有正文为纯文本，不手写 HTML。脚本不抓取来源，`access` 和 `editor_reviewed` 只能反映执行者实际阅读及审定，不能因为想通过校验而填写。

## 本期对象

- `brief_date`：`YYYY-MM-DD`，本期用户时区日期。
- `focus`：约 150—300 字，基于已选卡片的今日焦点；本期少且无足够内容时可短，不能编造补长。
- `keywords`：三个短关键词。
- `search_log`：按检索项留痕的数组，**不设 6 组上限**；每条对象为：
  `{"baseline_id":"P1..P6|M1..M5|S1..S3|EXTRA","direction":"检索方向","queries":["实际检索词"],"outcome":"采用|命中未用|无命中","reason":"outcome为命中未用时必填"}`。
  必须覆盖[每日检索基线清单](search-baseline.md)全部 14 项必跑基线（政策 `P1`–`P6`、市场 `M1`–`M5`、舆情 `S1`–`S3`），缺任一项即 FAIL；触发式补充检索可用 `EXTRA` 或 `EXT-*` 追加。
- `empty_section_audit`：对象，可为空 `{}`；**当政策、市场、舆情任一节主卡数为 0 时，必须包含对应键（`policy`／`market`／`sentiment`）**，其值为 `{"queries":["实际检索词"],"hits":"命中了什么","why_unused":"为何不能采用"}`，三项均非空。
- `previous_review`：近 7 日去重、上期线索池核查与续报衔接结果；未提供历史材料时说明未核范围。
- `corrections`：本期更正的文字数组，无则空数组。需要更正时写清原错及依据；更正来源同时列入相关卡片来源。
- `coverage_note`：主卡少于 **6 条**时必须明确说明检索范围与缺口，任何有来源受阻／材料缺口的期次也如实写；无缺口可为空字符串。
- `editor_reviewed`：人工完成全文证据、判断和引文审阅后才填 `true`。
- `cards`：主卡数组，常规目标 **6—8 条精品**（上限 **9 条**），合格内容不足可少于 6 条（须配 `coverage_note` 及必要的 `empty_section_audit`）。
- `briefs`（可选）：简讯数组，默认 `[]`。用于承接超出 9 张主卡上限或单行即可交代的合规增量事项，每条对象为 `{"section":"policy|market|sentiment","title":"简短标题","summary":"一句话事实与口径","published":"YYYY-MM-DD","publisher":"发布主体","url":"https://...","access":"full_original|full_media"}`（`policy` 须为 `full_original`）。
- `leads`（可选）：跨天跟踪线索池数组，默认 `[]`。每条对象为 `{"lead":"待跟进线索","first_seen":"YYYY-MM-DD","next_step":"下一步核查动作","due_date":"YYYY-MM-DD","status":"tracking|used|dropped","drop_reason":"status为dropped时必填"}`（`status` 默认 `tracking`）。处于 `tracking` 状态且 `(brief_date - first_seen) > 5 天` 的线索将校验失败，必须采用或填写废弃理由。

## 每条主卡

- `section`：`policy`／`market`／`sentiment`。
- `kind`：
  - `policy`：`处罚`／`行政强制措施`／`执法检查限期整改`／`行政约谈`／`提醒告诫`／`合规提示`／`行政公示`／`征求意见稿`／`拟处罚`／`专项整治`；
  - `market`：`机构经营`／`资本动作`／`产品师资`／`行业数据`／`AI落地`；
  - `sentiment`：`司法风险`／`投诉维权`／`媒体调查`／`平台治理`。
  - 纯考务日程不是允许类别。
- `title`、`fact`、`scope`、`verdict`、`reasoning_boundary`：均非空。分别为陈述标题、事实段、适用对象、行业研判及其证据／推理限制。禁用第二人称及指令式表达；但引文 `quote` 允许原样保留原文中的“你单位”等称谓。
- `event_date`：事件发生时间，如 `2026-11-27`；原文未交代明确写 `未披露`，不能以此绕过来源发布日期。
- `data_period`：报告期／时点及口径。
  - `机构经营` 必填；
  - `资本动作` **必填**，且须写明「收盘」和交易日（如 `2026-12-01收盘`），不得含「盘中」「开盘」「早盘」「午盘」「实时」「集合竞价」；
  - `行业数据` **必填**，且须显式标明 `报名期`、`缴费确认` 或 `最终` 之一；
  - 其他类别按需填写。
- `document_no`：`policy` 必填，原件确无文号可填 `原文无文号`，不得猜。
- `boundary_exception`（可选）：默认空字符串 `""`。当非考录类主体按“规则可迁移性”破例入卡时必填，写明规则如何迁移到考录类培训；**每期最多 2 条**。
- `note`：补充口径或缺口，可为空。
- `sources`：至少一个 `{"publisher":"发布者","title":"原文标题","published":"YYYY-MM-DD","url":"https://...","access":"full_original或full_media","quote":"实际读到的关键短句"}`。首项是主来源；`policy` 首项必须为 `full_original`。
- `ai_topic`：默认 `false`；确涉 AI 条款、真实落地或平台 AI 治理时为 `true`。
- `historical_comparison`：默认 `false`；为 `true` 时须附 `comparison_evidence`（至少三个不重复周期，每条 `access` 为 `full_original`）。

## 命令与范围

```bash
python3 scripts/brief.py lint /绝对路径/本期输入.json
python3 scripts/brief.py render /绝对路径/本期输入.json --output-dir /绝对路径/本次任务目录 [--auto-version] [--leads-dir /绝对路径/公考简报线索池]
python3 scripts/brief.py check /绝对路径/YYYY-MM-DD-公考培训行业动态简报.html --input /绝对路径/本期输入.json
```

- `lint`：渲染前一次列出全部字段、基线覆盖、空节审计、收盘／阶段口径、禁用词与线索超期问题，避免反复单点报错。
- `render`：读取已审定 JSON，生成 `YYYY-MM-DD-公考培训行业动态简报.html` 和 `YYYY-MM-DD-公考培训行业动态简报-证据.json`；若输入含非空 `leads`，同时输出 `YYYY-MM-DD-线索池.json`（传 `--leads-dir` 时同步写入用户指定的共享线索池目录）。
  - 默认拒绝覆盖已有同名成品；
  - 传入 `--auto-version` 且目标目录已有同名成品时，自动写入下一个不存在的 `v2/`、`v3/` 子目录，**永不删除或覆盖旧版**。
- `check HTML --input JSON`：只读核对成品 HTML 结构、CSS、链接、字段级禁用词（排除 `.quote` 原文直引）及与输入的完全一致性。脚本提示的强因果／历史比较语句需人工复核。

生成后提供 HTML 入口和简短口头摘要：1—2 件重要事项、口径提醒／更正、前期衔接（含线索池进展）、未核项。不产 PNG、不设自动任务，不因生成而自动发表或入库。
