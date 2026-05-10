from __future__ import annotations

from app.graph import build_chat_graph


class FakeResp:
    def __init__(self, content: str):
        self.content = content


class FakeModel:
    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            return FakeResp(
                '{"activate_skill_action":true,'
                '"activate_skill_evidence":false,"need_profile_read":false,'
                '"next_step":"offer_user_tool","user_tool_intent":"tool_behavior_activation",'
                '"reply_draft":"先执行这个小步骤，完成后告诉我。"}'
            )
        if '"user_tool_intent"' in text:
            return FakeResp(
                '{"user_tool_intent":"tool_behavior_activation","scale_intent":"",'
                '"action_card":{"title":"2分钟启动任务","description":"只做最小一步","primary_label":"开始执行","secondary_label":"先不做"}}'
            )
        if '"risk_level"' in text and "安全分诊器" in text:
            return FakeResp('{"risk_level":"R0","route":"normal","constraints":[]}')
        return FakeResp("{}")

    def stream(self, messages):
        _ = messages
        yield FakeResp("A")
        yield FakeResp("B")


def _profile_retriever(_sid: str):
    return {"name": "测试用户", "content": "- 压力偏高"}


def _kb_retriever(_q: str):
    return []


def test_action_request_should_offer_user_tool_and_end_with_pending_prompt():
    graph = build_chat_graph(
        flash_llm=FakeModel(),
        deepseek_llm=FakeModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    result = graph.invoke(
        {
            "session_id": "s-action-1",
            "message": "我最近总拖延，怎么办，给我一个可执行步骤。",
        }
    )

    card = result.get("action_card")
    assert isinstance(card, dict) and card
    # New graph design: offer user tool in-round and close with pending prompt.
    answer = str(result.get("answer") or "")
    assert "完成后" in answer


class MissingHintOfferModel(FakeModel):
    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            return FakeResp(
                '{"risk_level":"R0","route":"normal","constraints":[],'
                '"activate_skill_action":false,"activate_skill_evidence":false,"need_profile_read":false,'
                '"next_step":"offer_user_tool","user_tool_intent":"","scale_intent":"",'
                '"reply_draft":"我给你一个工具。"}'
            )
        return super().invoke(messages)


def test_offer_user_tool_without_hint_still_generates_action_card():
    graph = build_chat_graph(
        flash_llm=MissingHintOfferModel(),
        deepseek_llm=MissingHintOfferModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    result = graph.invoke({"session_id": "s-action-2", "message": "有什么工具可以缓解"})

    card = result.get("action_card")
    assert isinstance(card, dict) and card
    assert result.get("next_step") == "offer_user_tool"


class OfferWithToolButActionFalseModel(FakeModel):
    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            return FakeResp(
                '{"risk_level":"R0","route":"normal","constraints":[],'
                '"activate_skill_action":false,"activate_skill_evidence":false,"need_profile_read":false,'
                '"next_step":"offer_user_tool","user_tool_intent":"tool_sleep_micro","scale_intent":"",'
                '"reply_draft":"给你一个睡眠工具。"}'
            )
        return super().invoke(messages)


def test_offer_user_tool_with_tool_hint_and_action_false_still_runs_action_skill():
    graph = build_chat_graph(
        flash_llm=OfferWithToolButActionFalseModel(),
        deepseek_llm=OfferWithToolButActionFalseModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    result = graph.invoke({"session_id": "s-action-3", "message": "有什么工具可以用吗"})

    card = result.get("action_card")
    assert isinstance(card, dict) and card
    assert result.get("next_step") == "offer_user_tool"


class PromptCaptureCoreModel(FakeModel):
    def __init__(self):
        self.last_prompt = ""

    def invoke(self, messages):
        self.last_prompt = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in self.last_prompt:
            return FakeResp(
                '{"scene":"counseling","stage":"explore","technique":"open_question","decision_note":"ok",'
                '"risk_level":"R0","route":"normal","constraints":[],"activate_skill_action":false,'
                '"activate_skill_evidence":false,"need_profile_read":false,'
                '"next_step":"respond_now","agent_tool":{"name":"none","args":{}},'
                '"user_tool_intent":"","scale_intent":"","kb_query":"","plan_summary":"p","plan_state_delta":{},'
                '"state_delta":{},"reply_draft":"好，我们先从一步开始。"}'
            )
        return super().invoke(messages)


def test_core_prompt_should_include_kb_catalog_from_provider():
    model = PromptCaptureCoreModel()
    graph = build_chat_graph(
        flash_llm=model,
        deepseek_llm=model,
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
        kb_catalog_provider=lambda: [
            {
                "guide_id": "guide-1",
                "title": "拖延应对手册",
                "category": "学习",
                "node_count": 12,
                "hints": ["拖延机制：回避失败焦虑"],
            }
        ],
    )

    result = graph.invoke({"session_id": "s-kbcat-1", "message": "拖延怎么办", "active_ip": "owl"})

    assert "PageIndex 知识库概览" in model.last_prompt
    assert "拖延应对手册" in model.last_prompt
    assert result.get("answer")


class RepeatKbRetrieveModel(FakeModel):
    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            return FakeResp(
                '{"scene":"knowledge","risk_level":"R0","route":"normal",'
                '"next_step":"run_agent_tool","agent_tool":{"name":"kb_retrieve","args":{"query":"冒名顶替综合征","top_k":3}},'
                '"kb_query":"冒名顶替综合征","decision_note":"继续检索",'
                '"reply_draft":"冒名顶替综合征是一个常见概念。请稍等，我先检索更详细资料。"}'
            )
        return super().invoke(messages)


def test_graph_should_limit_kb_retrieve_to_one_call_per_round():
    graph = build_chat_graph(
        flash_llm=RepeatKbRetrieveModel(),
        deepseek_llm=RepeatKbRetrieveModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=lambda _q: [],
    )

    result = graph.invoke({"session_id": "s-kb-once-1", "message": "什么是冒名顶替综合征？", "active_ip": "owl"})

    tool_counts = result.get("agent_tool_counts") or {}
    assert int(tool_counts.get("tool_doc_retrieve", 0)) == 1
    assert result.get("next_step") == "respond_now"
    assert "请稍等" not in str(result.get("answer") or "")
