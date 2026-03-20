# 心语领航 PRD（MVP 可执行版）

## 1. 文档信息
- 文档名称：心语领航 PRD（MVP 可执行版）
- 版本：v1.4
- 日期：2026-03-05
- 适用范围：Web Demo（前端 React + 后端 FastAPI + LangGraph + PocketBase + PageIndex）
- 产品定位：心理支持与自助领航，不提供医疗诊断

## 2. 产品目标与边界
### 2.1 产品目标
1. 降低大学生心理支持进入门槛，提升首次参与率。
2. 将“被理解”转化为“可执行动作”，提升自助干预执行率。
3. 通过可追溯文档引用提升建议可信度。
4. 建立长期个体化档案，提升连续支持质量。

### 2.2 北极星指标（MVP 60 天目标）
1. 首次会话完成率 >= 70%
2. 平均有效对话轮次 >= 6
3. 行动卡启动率 >= 45%
4. 行动卡完成率 >= 30%
5. 文档引用点击率 >= 25%
6. 次日留存 >= 25%

### 2.3 非目标（MVP）
1. 不做医疗诊断结论。
2. 不替代线下心理咨询或危机干预。
3. 不在前端暴露原始推理细节和敏感风险判定规则。
4. 不在 PRD 中展开接口字段级详细设计（另行放到详细设计文档）。

## 3. 用户分层与体验漏斗
### 3.1 目标用户
1. 探索型：对心理话题好奇，但没有明确问题。
2. 倾诉型：有情绪压力，想被理解和接住。
3. 求解型：希望得到具体建议并尝试行动。

### 3.2 典型场景
**情绪与压力解决（更偏向水豚场景）：**
1. 学业压力（考试周、拖延、效率低）
2. 关系冲突（舍友、恋爱、分手、导学）
3. 睡眠问题（入睡困难、反刍）
4. 情绪波动（焦虑、低落、无助）
**自我探索与心理学科普（更偏向猫头鹰场景）：**
5. 自我探索（人格特质探讨、依恋类型、社交能量边界梳理）
6. 行为机制好奇（做梦的意义、潜意识拖延、精神内耗拆解）
7. 思维模式优化（重建成长型思维、打破冒名顶替综合征）

### 3.3 漏斗与转场
1. 第一层：探索（愿意来）
2. 第二层：树洞（愿意说）
3. 第三层：行动（愿意做）

| From | To | 触发条件 |
|---|---|---|
| 探索 | 树洞 | 连续出现情绪表达或负面叙述 |
| 树洞 | 行动 | 用户主动求解（怎么办/想改善） |
| 行动 | 复盘 | 工具或量表执行完成并回流 |
| 任意 | 安全分流 | 命中高风险规则 |

## 4. 主体会话框架（Core + Optional，系统主引擎）
### 4.1 核心定义
1. 第 4 章是会话引擎主框架，后续章节都服务于本章。
2. 单轮采用 `Core + Optional`：
- `Core Skills` 默认加载并完成主判断（仅 `skill_dialogue + skill_safety`）。
- `Optional Skills` 注册但按需激活（`skill_action/skill_evidence`）。
3. 会话角色由用户选择并在会话内锁定：
- `selected_role=owl|capybara`
- `role_locked=true`（会话中不自动切换角色）
4. 工具分两类：
- 用户执行工具（用户点击开始后执行）
- 智能体执行工具（系统自动执行，如文档检索、档案读取）
5. 不使用全局 `plan` 对象，采用“走一步看一步”。
6. 每步只做一个主决策；每轮最多一个 Optional 分支。
7. 每轮维持 `goal -> action -> feedback` 回路。

### 4.2 单轮状态机（Core + Optional）
```mermaid
stateDiagram-v2
    [*] --> IDLE: 等待用户输入
    IDLE --> CORE_STEP: 收到用户消息

    CORE_STEP --> OPTIONAL_SKILL_RUNNING: 激活 Optional Skill
    CORE_STEP --> RESPONDING: 无 Optional 激活

    OPTIONAL_SKILL_RUNNING --> AGENT_TOOL_RUNNING: 触发智能体执行工具
    OPTIONAL_SKILL_RUNNING --> USER_TOOL_PENDING: 触发用户执行工具入口
    OPTIONAL_SKILL_RUNNING --> RESPONDING: 无工具可触发

    AGENT_TOOL_RUNNING --> RESUME_CORE: 工具结果回流
    RESUME_CORE --> CORE_STEP: 继续判定下一步
    USER_TOOL_PENDING --> USER_TOOL_RUNNING: 用户点击开始
    USER_TOOL_PENDING --> RESPONDING: 用户跳过
    USER_TOOL_RUNNING --> RESUME_CORE: 执行结果回流

    RESUME_CORE --> RESPONDING: 无后续工具时生成整合回复
    RESPONDING --> DONE: 本轮收口

    IDLE --> SAFETY_FLOW: 命中高风险
    CORE_STEP --> SAFETY_FLOW: 命中高风险
    OPTIONAL_SKILL_RUNNING --> SAFETY_FLOW: 命中高风险
    AGENT_TOOL_RUNNING --> SAFETY_FLOW: 命中高风险
    USER_TOOL_PENDING --> SAFETY_FLOW: 命中高风险
    USER_TOOL_RUNNING --> SAFETY_FLOW: 命中高风险
    RESUME_CORE --> SAFETY_FLOW: 命中高风险
    SAFETY_FLOW --> DONE: 输出安全分流信息
```

状态说明：
1. `CORE_STEP`：默认加载 `skill_dialogue + skill_safety`，完成主判断与 Optional 激活决策。
2. `OPTIONAL_SKILL_RUNNING`：执行被激活的 Optional Skill（action/memory/evidence）。
3. `AGENT_TOOL_RUNNING`：系统自动执行智能体工具。
4. `USER_TOOL_PENDING`：展示入口，等待用户开始或跳过（每轮仅一个入口）。
5. `USER_TOOL_RUNNING`：用户执行工具/量表流程。
6. `RESUME_CORE`：把工具结果回流到 Core，可继续触发下一次 Agent Tool。
7. `SAFETY_FLOW`：高风险优先覆盖常规路径。

### 4.3 单轮执行循环（走一步看一步）
```mermaid
stateDiagram-v2
    [*] --> LOAD_CONTEXT
    LOAD_CONTEXT: load\n加载档案快照/状态/风险提示
    CORE_DECIDE: core_step\nCore(skill_dialogue+skill_safety)决策
    OPTIONAL_SKILL_GATE: optional_skill_gate\n是否激活 Optional Skill
    OPTIONAL_SKILL_EXEC: optional_skill_exec\n执行 Optional Skill
    AGENT_GATE: agent_gate\n是否触发智能体工具
    AGENT_EXEC: agent_exec\n执行 1 个智能体工具
    USER_GATE: user_gate\n是否推荐用户执行工具
    USER_EXEC: user_exec\n执行 1 个用户工具流程
    MERGE_REPLY: merge\n整合结果生成最终回复
    STOP_CHECK: stop_check\n是否结束本轮
    END_ROUND: end\n写入并结束

    LOAD_CONTEXT --> CORE_DECIDE
    CORE_DECIDE --> OPTIONAL_SKILL_GATE
    OPTIONAL_SKILL_GATE --> OPTIONAL_SKILL_EXEC: yes
    OPTIONAL_SKILL_GATE --> MERGE_REPLY: no
    OPTIONAL_SKILL_EXEC --> AGENT_GATE
    AGENT_GATE --> AGENT_EXEC: yes
    AGENT_GATE --> USER_GATE: no
    AGENT_EXEC --> CORE_DECIDE: 结果回流后再决策
    USER_GATE --> USER_EXEC: yes
    USER_GATE --> MERGE_REPLY: no
    USER_EXEC --> MERGE_REPLY
    MERGE_REPLY --> STOP_CHECK
    STOP_CHECK --> CORE_DECIDE: should_stop = false
    STOP_CHECK --> END_ROUND: should_stop = true
    END_ROUND --> [*]
```

循环约束（写入主引擎）：
1. 每轮 LLM 调用上限 `3`（计入 `agent_core_step` 与 `optional_skill_execute`）。
2. Optional Skill 仅在被激活且未超出 LLM 预算时执行。
3. 智能体工具可同轮循环，但有次数上限：`tool_doc_retrieve<=1/轮`、`tool_profile_read<=1/轮`。
4. 用户执行工具每轮最多 `1` 个入口。
5. 优先级：`safety > optional_skill > agent_tool(profile/doc) > user_tool`。
6. 任一预算超额时，当前轮停止追加执行并延后到下一轮。
7. 延后时展示状态气泡：`我先给你一个可执行版本，下轮补充依据/档案细节。`

### 4.4 Skills 加载策略（服务主引擎）
#### 4.4.1 Core Skills（默认加载）
1. `skill_safety`
2. `skill_dialogue`

#### 4.4.2 Optional Skills（按需加载）
1. `skill_action`：当 `skill_dialogue` 判定需要用户动作/量表时激活。
2. `skill_evidence`：当 `skill_dialogue` 判定 `need_evidence_level=strong` 且预算允许时激活。

#### 4.4.3 加载规则
1. `CORE_STEP` 必须加载全部 Core Skills。
2. Optional 由 `skill_dialogue` 产出的激活信号触发。
3. 同一步最多激活 1 个 Optional Skill。

### 4.5 工具触发与执行（服务主引擎）
#### 4.5.1 用户执行工具触发
1. `skill_dialogue` 判定 `activate_skill_action=true` 后，激活 Optional `skill_action`。
2. `skill_action` 输出 `user_tool_intent` / `scale_intent`。
3. 前端统一入口：`开始执行 / 先不做`。
4. 完成后统一回执：`status/result_payload/pre_score/post_score/one_line_reflection`。

#### 4.5.2 智能体执行工具触发
1. 文档检索触发：`skill_dialogue` 判定 `need_evidence_level=strong` 且 `tool_doc_retrieve` 次数未达上限。
2. 心灵档案读取触发：`skill_dialogue` 判定 `need_profile_read=true` 且 `tool_profile_read` 次数未达上限（首轮默认读取快照）。
3. 智能体工具自动执行，无需用户点击确认。
4. 执行结果回流 `RESUME_CORE`，用于生成最终回复与状态气泡。

### 4.6 LangGraph 会话编排（对齐 Core + Optional）
节点序列：
1. `guard_load_context`（风险检查 + 注入基础上下文）
2. `agent_core_step`（Core Skills 决策）
3. `optional_skill_gate`（是否激活 Optional Skill + LLM 预算校验）
4. `optional_skill_execute`（执行 skill_action/skill_evidence）
5. `agent_tool_gate`（是否触发智能体工具 + 次数预算校验）
6. `agent_tool_execute`（执行文档检索/档案读取）
7. `user_tool_gate`（是否发起用户工具入口）
8. `user_tool_execute`（执行用户工具/量表流程）
9. `merge_reply`（整合结果并生成回复）
10. `stop_check`（判断是否结束本轮）
11. `archive_write`（写入会话与事实层）

循环边：
1. `optional_skill_gate=true` -> `optional_skill_execute` -> `agent_tool_gate`
2. `optional_skill_gate=false` -> `merge_reply`
3. `agent_tool_gate=true` -> `agent_tool_execute` -> `agent_core_step`（循环）
4. `agent_tool_gate=false` -> `user_tool_gate`
5. `user_tool_gate=false` -> `merge_reply`
6. `user_tool_gate=true` -> `user_tool_execute` -> `merge_reply`
7. `stop_check=false` -> 回到 `agent_core_step`
8. `stop_check=true` -> `archive_write`

节点输出示例：
- `guard_load_context.out`: `{risk_level, profile_snapshot, session_state, case_formulation_state?}`
- `agent_core_step.out`: `{active_ip, core_decision, reply_draft, need_evidence_level, activate_skill_action, activate_skill_evidence, need_profile_read, state_delta, memory_update_intent, constraints}`
- `optional_skill_execute.out`: `{activated_skill, user_tool_intent?, scale_intent?, evidence_summary?, citations?, state_delta, budget_state}`
- `agent_tool_execute.out`: `{agent_tool_type, agent_tool_result, citations?, profile_hits?, state_delta}`
- `user_tool_execute.out`: `{user_tool_type, result_payload, pre_score?, post_score?, state_delta}`
- `merge_reply.out`: `{final_reply, action_card?, citations?, archive_bubble?, state_delta, defer_reason?}`
- `stop_check.out`: `{should_stop, stop_reason}`

### 4.7 双 IP 策略
#### 4.7.1 角色定位
| IP | 定位 | 共同能力 | 优先策略 |
|---|---|---|---|
| 猫头鹰 | 探索与认知引导者 | 探索 + 情绪支持 + 行动建议 | 机制解释、结构化求解、证据优先 |
| 水豚 | 情绪承接与稳定陪伴者 | 探索 + 情绪支持 + 行动建议 | 情绪承接、稳定化、最小行动优先 |

#### 4.7.2 切换规则
1. 新会话默认猫头鹰。
2. 用户可在首页左右滑动选择角色后进入会话。
3. 会话开始后角色锁定，不自动切换。
4. 会话中若用户点击切换角色，则开启新会话并使用新角色。
5. 命中风险分流时，安全流程优先级仍高于角色差异。

### 4.8 停止条件（每轮）
1. 已产出可交付回复且无需继续操作。
2. 已发出执行入口卡片，等待用户操作。
3. 命中高风险分流。
4. 达到步数上限。

## 5. Skills 定义（会话技能 + 工具技能）
### 5.1 技能分类
| 技能类别 | Skill ID | 类型 | 默认加载 | 主导 IP | 主要输出 |
|---|---|---|---|---|---|
| 会话核心技能 | `skill_dialogue` | Core | 是 | 共享 | `reply_strategy`, `intent_frame`, `need_evidence_level`, `need_profile_read`, `state_delta` |
| 会话核心技能 | `skill_safety` | Core | 是 | 共享 | `risk_level`, `route`, `constraints` |
| 工具技能（用户执行） | `skill_action` | Optional | 否 | 共享（按角色优先级配置） | `user_tool_intent`, `scale_intent`, `action_card` |
| 工具技能（智能体执行） | `skill_evidence` | Optional | 否 | 共享（猫头鹰强化） | `kb_query`, `citations`, `evidence_summary` |

### 5.2 工具技能定义（你说的两类）
#### 5.2.1 用户执行工具技能（`skill_action`）
定义：
1. 负责定义“用户可执行哪些工具/量表、何时触发、如何给入口”。
2. 不负责真正执行，执行由用户点击后进入工具流程。

可触发工具：
1. 呼吸、情绪叙事、行为激活、问题解决卡、睡眠微流程。
2. PHQ-2、GAD-2、PHQ-9、GAD-7、ISI。

触发时机：
1. 用户明确求解（怎么办/怎么做）。
2. 连续痛苦未改善，需要最小行动或量表分层。
3. 用户拒绝后不施压，回承接并延后触发。

#### 5.2.2 智能体执行工具技能（`skill_evidence` + 对话内置触发）
定义：
1. 负责定义“智能体可自动执行哪些工具、何时执行”。
2. 执行无需用户点击，结果回流给 `core_step` 继续判定。

可触发工具：
1. `tool_doc_retrieve`（文档检索与引用）。
2. `tool_profile_read`（心灵档案读取）。
3. `tool_profile_update`（用户 action 后的档案事实更新，事件触发）。

触发时机：
1. `need_evidence_level=strong` -> 文档检索。
2. `need_profile_read=true` 或首轮 -> 档案读取。
3. 用户完成工具/量表/打卡 -> 档案更新。

### 5.3 `skill_safety`（Core）
包含能力：
1. 风险识别（`R0-R3`）。
2. 风险分流路由（常规/危机支持/紧急求助）。
3. 高风险约束注入（如“禁止常规建议”）。

输入：
1. 用户当轮文本与最近轮上下文。
2. 风险关键词与行为信号。

输出：
1. `risk_level`
2. `route`（`normal|safety_flow`）
3. `constraints`

边界：
1. 不输出诊断结论。
2. 不伪造风险结果与证据。

### 5.4 `skill_dialogue`（Core）
包含能力：
1. 承接、澄清、解释、收口的对话编排。
2. 识别“探索/倾诉/求解”当前意图。
3. 判定文档依据强度（`need_evidence_level: none|light|strong`）。
4. 判定本轮是否需要深度读取心灵档案（`need_profile_read`）。
5. 负责会话状态更新（`state_delta` / `memory_update_intent`）。
6. 短句优先与可执行表达控制。

输入：
1. 用户输入与 `session_state`。
2. 当前 `active_ip` 与语气偏好。

输出：
1. `reply_strategy`
2. `intent_frame`
3. `need_evidence_level` // `none|light|strong`
4. `activate_skill_action`
5. `activate_skill_evidence` // 仅当 `need_evidence_level=strong` 且预算允许
6. `need_profile_read`
7. `state_delta`
8. `memory_update_intent`
9. `next_hint`

边界：
1. 不直接执行工具。
2. 不做命令式、羞辱式表达。

### 5.5 `skill_action`（Optional，用户执行工具技能）
包含能力：
1. Tool/量表推荐决策（由 `skill_dialogue` 激活后执行）。
2. 入口卡片生成（开始/先不做）。
3. 执行后回流与下一步建议。

输入：
1. 用户求解意图、痛苦持续信号。
2. 最近工具/量表结果与拒绝历史。

输出：
1. `user_tool_intent`
2. `scale_intent`
3. `action_card`
4. `followup_hint`

边界：
1. 同轮不推荐多个用户动作入口。
2. 用户拒绝后不重复施压。
3. 评分和分层由规则引擎计算，模型不直接算分。

### 5.6 `skill_evidence`（Optional，智能体执行工具技能）
包含能力：
1. 仅在 `need_evidence_level=strong` 时执行文档检索。
2. 构建 `kb_query` 与检索参数建议。
3. 生成带出处的证据摘要（标题/页码/片段）。

输入：
1. 用户问题与 `intent_frame`。
2. 文档域限制、类别限制、可用 `doc_ids`。

输出：
1. `kb_query` + 参数建议
2. `evidence_summary` + `citations`

边界：
1. `need_evidence_level=light` 时不触发检索，只返回机制解释建议。
2. 无可靠命中必须明确“未命中”。
3. 禁止编造页码、节点、引用。

### 5.7 角色优先级配置（同能力，不同侧重）
1. 共同点：两角色都可执行探索、情绪支持、行动建议、文档引用和档案读取。
2. 猫头鹰优先级：`dialogue(机制解释+状态更新) -> evidence -> action`。
3. 证据分层上，猫头鹰更容易从 `light` 升到 `strong`。
4. 水豚优先级：`dialogue(情绪承接+状态更新) -> action -> evidence`。
5. 证据分层上，水豚默认 `strong` 更保守，除非用户明确要依据/推荐阅读。
6. 角色差异只影响策略权重，不屏蔽任何核心能力。

## 6. 用户执行工具（User-Run）
### 6.1 工具范围
| 工具簇 | 代表工具 | 触发方 | 执行方式 |
|---|---|---|---|
| 情绪与稳定 | 呼吸、情绪叙事 | `skill_action`（Optional，由 `skill_dialogue` 激活） | 用户点击后半窗口执行 |
| 行动与问题解决 | 行为激活、问题解决卡、睡眠微流程 | `skill_action`（Optional，由 `skill_dialogue` 激活） | 用户点击后半窗口执行 |
| 自我筛查 | PHQ-2、GAD-2、PHQ-9、GAD-7、ISI | `skill_action`（Optional，由 `skill_dialogue` 激活） | 用户点击进入量表流程 |

### 6.2 执行 Contract（参数受控）
1. `skill_dialogue` 输出 `activate_skill_action=true` 后，执行 `skill_action` 产出 `user_tool_intent` / `scale_intent`。
2. Validator：白名单过滤、边界修正、审计日志。
3. Permission Gate：生成入口卡片（`开始执行/先不做`）。
4. Executor：用户点击 `开始执行` 后执行。
5. 回执统一：`status/result_payload/pre_score/post_score/one_line_reflection`。

### 6.3 参数白名单（首版）
1. 流程型工具：`duration_sec`、`step_variant`、`language`。
2. 量表型工具：`scale_type`、`locale`、`retry_allowed`。

### 6.4 干预匹配矩阵（用户执行工具）
| 场景 | 推荐 Tool | 主触发 Skill | 禁用条件 | 备注 |
|---|---|---|---|---|
| 短时焦虑、躯体紧张、情绪过载 | `tool_breathing` | `skill_action` | R2/R3、拒绝许可 | 2 分钟优先 |
| “说不清”“脑子乱” | `tool_emotion_narrative` | `skill_action` | R2/R3 | 先稳态后叙事 |
| 低动力、拖延 | `tool_behavior_activation` | `skill_action` | 明显危机、严重失眠未处置 | 只给 1 个最小动作 |
| “怎么办/没头绪” | `tool_problem_solving` | `skill_action` | 未承接、风险未评估 | 先拆可控再行动 |
| 入睡困难、夜间反刍 | `tool_sleep_micro` | `skill_action` | 当下高风险、拒绝许可 | 可与 ISI 联动 |
| 探索/求知且无痛苦负荷 | 不推 Tool | `skill_dialogue` | - | 保持轻探索 |

### 6.5 量表工具设计（用户视角）
1. 量表入口：`开始量表/先不做`。
2. 量表类型：PHQ-2、GAD-2、PHQ-9、GAD-7、ISI。
3. 用户完成后提交，系统计算分层并回流会话。
4. 量表结果页必须展示：分数、分层说明、下一步建议、"筛查不是诊断"提示。

## 7. 智能体执行工具（Agent-Run）
### 7.1 工具清单
| Agent Tool | 作用 | 触发条件 | 结果展示 |
|---|---|---|---|
| `tool_doc_retrieve` | PageIndex 文档检索与引用 | `need_evidence_level=strong` 且预算允许 | `已检索 xx 篇相关文档` 气泡 + 可跳转引用 |
| `tool_profile_read` | 心灵档案读取（画像+事实摘要） | `skill_dialogue` 判定 `need_profile_read=true` 或会话首轮快照加载 | `本次回答结合 xxx 的心灵档案` 气泡 |
| `tool_profile_update` | 档案事实更新 | 用户完成量表/工具/打卡后事件触发 | 不单独弹窗，写入后用于后续轮次 |

### 7.2 文档检索工具（PageIndex）
1. 文档范围：高校心理自助手册（压力、幸福、拖延、恋爱分手、舍友关系、导学关系、学习策略等）。
2. `need_evidence_level=light`：不触发检索，仅给“通用机制解释 + 最小行动”。
3. `need_evidence_level=strong`：触发 `skill_evidence` 组装查询并执行检索。
4. 每条引用必须含：`guideId/title/page/nodeId/snippet`。
5. 引用点击后进入指南详情并自动定位页码。
6. 无可靠命中时明确“本轮未命中文档”。
7. 参数白名单：`query`、`top_k(1-10)`、`category_filters`、`doc_ids`、`rerank`、`citation_mode`、`target_granularity`、`page_window`。
8. 若本轮预算已用尽，延后到下一轮并展示气泡：`我先给你一个可执行版本，下轮补充依据。`

### 7.3 心灵档案工具（读取/更新）
1. 读取：
- `tool_profile_read` 在首轮读取 `profile_snapshot`，需要深度个性化时再读取事实摘要。
- 读取结果只提供“可用事实”，不允许模型臆造补全。
2. 更新：
- `tool_profile_update` 由用户 action 事件驱动（量表完成、工具完成、情绪打卡）。
- 事实层先更新，再异步更新画像层。
3. 展示：
- 当轮使用档案时展示档案气泡，支持展开结构化内容。

### 7.4 索引与可观测性
1. 默认段落级索引。
2. PDF 扫描件启用 OCR 兜底流程。
3. 后台展示索引状态：`pending/processing/ready/failed`。

## 8. 心灵档案数据模型（支撑 Agent Tool）
### 8.1 双层模型
1. 事实层：量表结果、情绪打卡、Tool 启停回执、主题标签、风险事件。
2. 画像层：高频困扰 Top3、有效 Tool Top3、沟通偏好、7 天趋势。

### 8.2 写入原则
1. 模型不可直接写事实层。
2. 事实层由用户 action 事件驱动写入（量表、工具、打卡）。
3. 画像层记录 `updated_at` 与来源事实数量。
4. 用户可纠正画像层。

### 8.3 个案概念化状态（水豚优先）
字段：`trigger_factors/maintain_factors/protective_factors/current_barriers/confidence`。

规则：
1. 水豚会话优先更新；猫头鹰会话默认只读或最小更新。
2. 无证据可为 `unknown`，不得强填。
3. 写入会话状态，不直接对用户展示。

### 8.4 与智能体工具联动
1. `tool_profile_read` 读取 `profile_summaries + profile_facts`，生成当轮可用档案上下文。
2. `tool_profile_update` 接收用户 action 回执并写入事实层。
3. 后续轮次由 Core 决策是否再次读取档案。

## 9. 信息架构与页面
### 9.1 页面结构
1. 首页（探索入口 + 聊天入口 + 今日心情）
2. 聊天页（状态气泡 + 正文 + 行动卡）
3. 工具页（呼吸、行为激活、问题解决、睡眠）
4. 量表页（问卷、结果、分层解释）
5. 指南阅读页（PDF、页码定位、节点预览）
6. 管理后台（上传、索引、预览、重建）

### 9.2 聊天状态展示
1. 档案使用：`本次回答结合 xxx 的心灵档案`
2. 文档检索：`已检索 xx 篇相关文档`
3. 思考过程：可折叠展示
4. 首条欢迎语：不展示档案/文档/思考状态

### 9.3 IP 交互
1. 聊天页显示当前 IP 徽标与名称。
2. 默认显示猫头鹰。
3. 首页支持左右滑动选择 IP 并开启会话。
4. 会话中不自动切换 IP。
5. 会话中点击切换 IP 时提示“将开启新会话”。
6. 新会话生效后提示当前模式。

### 9.4 首页开场配置
猫头鹰（默认）：
1. 开场：`你好，人类观察员上线。无论是情绪起伏还是行为迷思，背后都有有趣的心理学机制，今天我们聊点什么？`
2. 快捷提问：什么是冒名顶替综合征？、怎样培养成长型思维？、压力大能怎么快速回血？、恋爱中的依恋类型？
3. 工具入口：问题解决卡、学习专注微实验、拖延拆解器。

水豚（用户选择）：
1. 开场：`先不用着急变好，我在这里陪你慢慢说。`
2. 快捷提问：状态糟、焦虑缓解、睡不好、失败感。
3. 工具入口：2 分钟呼吸、情绪叙事卡、睡前安定流程。

## 10. 数据模型（PocketBase）
### 10.1 集合清单
1. `documents`
2. `sessions`
3. `messages`
4. `mood_checkins`
5. `tool_actions`
6. `scale_results`
7. `profile_facts`
8. `profile_summaries`
9. `safety_events`

### 10.2 关键字段
#### sessions
- `user_id` (text)
- `selected_role` (enum: owl/capybara)
- `role_locked` (bool, default=true)
- `role_selected_at` (datetime)
- `created` (datetime)
- `updated` (datetime)

#### documents
- `title` (text)
- `category` (text)
- `file` (file)
- `published` (bool)
- `index_status` (enum)
- `pageindex_doc_id` (text)
- `error_message` (text)

#### scale_results
- `user_id` (text)
- `session_id` (text)
- `scale_type` (enum: phq2/gad2/phq9/gad7/isi/risk)
- `raw_answers` (json)
- `score` (number)
- `level` (text)
- `advice` (text)
- `created` (datetime)

#### tool_actions
- `user_id` (text)
- `session_id` (text)
- `tool_id` (text)
- `tool_type` (enum: user_run/agent_run)
- `tool_intent` (json) // `user_tool_intent|scale_intent|agent_tool_intent`
- `validated_params` (json)
- `result_payload` (json)
- `status` (enum: offered/started/completed/skipped/failed)
- `pre_score` (number)
- `post_score` (number)
- `one_line_reflection` (text)
- `duration_sec` (number)
- `created` (datetime)

#### profile_facts
- `user_id` (text)
- `fact_type` (text)
- `fact_value` (json)
- `source` (text)
- `created` (datetime)

## 11. 非功能要求
1. 首 token 延迟 P95 <= 3.0s
2. SSE 断线重连成功率 >= 99%
3. PDF 跳页加载 <= 2.0s（本地）
4. 索引失败可重试且错误可见
5. 敏感数据访问有审计日志

## 12. 验收用例（UAT）
### 12.1 会话与状态
1. 输入“我觉得自己很不幸” -> 展示状态气泡 + 流式输出。
2. 首屏欢迎语 -> 不出现档案/文档/思考气泡。
3. 用户首轮痛苦表达（猫头鹰会话）-> 不自动切角色，仍可由 `skill_dialogue` 完成承接与支持。
4. 用户说“太长了” -> 下一轮切短句模式且保留核心信息。
5. 每轮输出 -> 包含内部回路字段（`goal/action/feedback_status`）。
6. 每轮开始 -> 必须加载 `profile_snapshot`；当 `selected_role=capybara` 时可额外加载 `case_formulation_state`。
7. 单轮执行 -> 按“core_step -> optional_skill_gate -> optional_skill_execute(可选) -> (agent_tool_gate -> agent_tool_execute -> core_step 可循环) -> user_tool_gate -> merge_reply”推进，达到停止条件后结束。
8. 当本轮 LLM/工具预算超额 -> 停止追加执行并展示“先给可执行版本，下轮补依据”气泡。

### 12.2 IP 与路由
1. 新会话默认猫头鹰。
2. 用户在首页选择水豚后进入会话 -> 整个会话保持水豚角色。
3. 会话中点击切换角色 -> 创建新会话，不影响当前会话历史。
4. 任意内容输入下均不自动换角。
5. 风险语句命中 -> 无条件优先安全分流。

### 12.3 用户执行 Tool 与量表
1. 推荐工具/量表后 -> 触发入口卡片，状态为 `offered`。
2. 用户点击开始 -> 状态变 `started`，进入半窗口执行。
3. 用户完成或跳过 -> 状态变 `completed|skipped`，并回流会话。
4. Tool 完成后由 `skill_action` 输出复盘（前后评分 + 一句反思）。
5. 流程型工具收到非白名单参数 -> 被丢弃且执行不受影响。
6. 量表结果页展示分数、分层说明与“筛查不是诊断”提示。

### 12.4 智能体执行工具
1. `need_evidence_level=light` -> 本轮不触发 `tool_doc_retrieve`。
2. `need_evidence_level=strong` -> 自动触发 `tool_doc_retrieve` 并展示文档检索气泡。
3. `skill_dialogue` 判定 `need_profile_read=true` -> 自动触发 `tool_profile_read` 并展示档案气泡。
4. 用户完成量表/工具后 -> 自动触发 `tool_profile_update` 写入事实层。
5. Agent Tool 参数越界 -> 自动裁剪并记录日志。

### 12.5 引用与跳转
1. 文档引用可点击并跳转到指南详情对应页。
2. 聊天记录中可看到“文档命中信息 + 引用片段 + 页码”。
3. 会话可追踪每一步路由与执行状态。
