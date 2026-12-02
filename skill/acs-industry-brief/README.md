# 公考培训行业动态简报

让AI按固定基线检索公考培训行业公开信息，逐条核对来源、日期与数据口径，生成一份可以用浏览器打开的HTML简报。

## 能做什么

- **固定三节**：**监管与政策、市场与同业、网络舆情**。以公务员考录培训为核心，覆盖事业单位、选调生、教资、三支一扶等考录类赛道及公考机构真实 AI 落地；非考录类主体仅在处罚裁量、退费算法、价格或合同规则可直接迁移时允许有限破例（每期最多 2 条，须标明迁移理由）。
- **14 项每日检索基线**：内置政策 6 项（`P1`–`P6`）、市场 5 项（`M1`–`M5`）、舆情 3 项（`S1`–`S3`）与触发式补充线，按检索项留痕；任一节为空须结构化说明跑了哪些词、命中了什么、为何未采用。
- **目标与版式**：常规目标 **6—8 条精品**（主卡上限 9 条，超出部分进入「简讯」区单行附来源），配套顶部速览目录、事件日与披露日分层、事实／原文关键句／适用对象分行及 `<details>` 折叠证据区。
- **口径硬校验**：`资本动作` 卡只用已收盘数据（禁盘中／开盘快照）；`行业数据` 卡须标明 `报名期`／`缴费确认`／`最终` 之一；禁用第二人称改为按字段检查，允许 `quote` 原文直引保留行政处罚书／判决书中的「你单位」等原文称谓。
- **交付文件**：HTML 简报、同批证据 JSON（保留输入原字节，不是原网页完整快照），以及当包含跨天跟踪线索时的 `YYYY-MM-DD-线索池.json`（超过 5 天须采用或注明废弃理由）。

## 第一次使用

把下面这段话交给你的AI：

```text
请读取 https://github.com/iamaresfive/acskill/tree/main/skill/acs-industry-brief
把acs-industry-brief完整包保存在我指定的工具目录，保留references、scripts、assets和agents。
先检查联网检索、读取来源、保存文件及Python 3.9以上执行能力，按当前客户端支持的方式安装或明确加载，不覆盖已有同名Skill。
准备好后按SKILL.md和references/search-baseline.md做一份今天的公考培训行业动态简报，先运行brief.py lint再渲染，交付可打开的HTML、同批证据JSON及可选线索池JSON。
信息不足如实说明；没有历史简报就说明未做历史去重。先做一份，不创建定时任务，不代发。
```

AI需要具备联网搜索、实际读取来源、文件读写和运行Python 3.9及以上版本的能力。脚本只使用标准库；不需要个人知识库或飞书连接。不能操作文件与命令的纯聊天环境，无法直接完成本包安装和文件生成。

## 装好以后

```text
使用acs-industry-brief，做一份今天的公考培训行业动态简报，交付HTML和证据JSON。
```

HTML用浏览器打开；抽查关键来源和数字。需要每天自动运行时，先单次跑通，再按所用工具另行配置。

## 看版式

[Agent生成的版式示例](examples/Agent生成的版式示例.html)是已有成品的展示副本。下载HTML后用浏览器打开；示例只用于看排版，未完成逐条原文核验，不作为新闻依据或本Skill验收结果。正式生成时，仍须按包内证据规则逐条读源。

## 文件与检查

- [SKILL.md](SKILL.md)：AI执行入口（v1.5）。
- [每日检索基线清单](references/search-baseline.md)：14 项必跑基线、触发式补充线与空节三问。
- [采编与证据规则](references/editorial.md)：选编边界、数据口径五条铁律、规则迁移破例与研判要求。
- [输入与交付格式](references/input-format.md)：本期JSON、简讯区、线索池与字段说明。
- `scripts/brief.py`：离线预检（`lint`）、排版（`render`）及结构检查（`check`）；`assets/style.css`：固定三节样式。
- `scripts/test_brief.py`：22 项合成回归用例，不是新闻资料。

```sh
python3 scripts/brief.py lint 本期输入.json
python3 scripts/brief.py render 本期输入.json --output-dir 本次成果目录 --auto-version
python3 scripts/brief.py check 本次成果目录/YYYY-MM-DD-公考培训行业动态简报.html --input 本期输入.json
```

版本 **v1.5** 支持独立安装位置，保护 Skill 包本身及按结构识别出的知识库；默认拒绝覆盖已有同名成品，重做或补检可使用 `--auto-version` 自动写入 `v2/`、`v3/` 子目录（永不删除旧版）。22 项离线回归与包结构校验通过；脚本通过不能证明消息真实或研判成立，仍需联网读源与人工审定。

本工具不自动外发、定时运行、发布或入库，不替代个人观点文章、单一机构经营建议或政治时政周报。

## 许可与商业授权

本 Skill 中由维护者有权授权的原创说明、提示词及配套源代码采用 [CC BY-NC 4.0](https://github.com/iamaresfive/acskill/blob/main/LICENSE) 许可。作者为 [iamaresfive](https://github.com/iamaresfive)，来源为 [acskill](https://github.com/iamaresfive/acskill)。具体适用范围见[许可范围说明](https://github.com/iamaresfive/acskill/blob/main/NOTICE.md)。

非商业用途可按协议使用。对外分享时请保留署名、来源和许可声明，并标明修改情况。商业授权可通过 [GitHub Issue](https://github.com/iamaresfive/acskill/issues/new) 联系维护者。
