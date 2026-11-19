# 作者内容审核

复核文章、口播稿和短帖。检查事实、逻辑和主线，按要求改稿。处理重复、空泛和模板化表达，保留作者原意与口吻。

当前版本为 `v1.1-public.1`，适合不同题材及行业。附带示例均为模拟片段。

## 怎么用

把稿件和这次的要求交给 AI。需要核对数字、引文或实际进度时，可以一并提供来源。只想改某段，直接指定范围。

```text
使用 $acs-author-review 复核这篇稿件。
先看事实、逻辑和主线，指出最影响判断的问题，并标出重复、空泛或像套话的句子。
只给意见，保留我的观点和口吻。
【粘贴稿件与必要背景】
```

要直接改稿，可以把最后一句换成「按上述要求修改第二节，直接给改后的文字」。

## 安装

保留完整的 `acs-author-review/` 目录。支持 Skill 的客户端可按其说明加载，再用 `$acs-author-review` 调用。其他客户端可让 AI 读取[执行规则](SKILL.md)，需要例子时再读[编辑情境](references/editorial-cases.md)。核对时效事实需要可用的搜索工具或原始资料。

如以前装过 `acs-content-review` 或 `acs-content-appeal-review`，可按需停用旧版本的自动发现入口，以免同时加载。旧版仍可在 Git 历史中查阅。

定稿后需要制作公众号发布材料时，可单独使用[公众号发布包](https://github.com/iamaresfive/acskill/blob/main/skill/acs-wechat-publish-pack/README.md)。 [公众号创作流程](https://github.com/iamaresfive/acskill/blob/main/docs/公众号创作流程与Skill.md)

## 许可与商业授权

本Skill中由维护者有权授权的原创说明、提示词及配套文件采用 [CC BY-NC 4.0](https://github.com/iamaresfive/acskill/blob/main/LICENSE) 许可。作者为 [iamaresfive](https://github.com/iamaresfive)，来源为 [acskill](https://github.com/iamaresfive/acskill)。具体范围见[许可范围说明](https://github.com/iamaresfive/acskill/blob/main/NOTICE.md)。

非商业用途可按协议使用；分享时保留署名、来源、许可并标明修改。商业授权可通过 [GitHub Issue](https://github.com/iamaresfive/acskill/issues/new) 联系维护者。
