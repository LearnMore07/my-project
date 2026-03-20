from __future__ import annotations

from app.services import AppConfig, DefaultServices


class PBParamGuardServices(DefaultServices):
    def __init__(self, profile_items: list[dict] | None = None, booking_items: list[dict] | None = None):
        self.profile_items = profile_items or []
        self.booking_items = booking_items or []
        self.calls: list[tuple[str, dict | None]] = []
        super().__init__(AppConfig())

    def _create_graph(self):
        return None

    def _pb_get(self, path: str, params: dict | None = None):
        self.calls.append((path, params))
        if params and "sort" in params:
            raise AssertionError("unexpected sort parameter")
        if "profile_facts" in path:
            return {"items": self.profile_items}
        if "counseling_bookings" in path:
            return {"items": self.booking_items}
        return {"items": []}


def test_list_counseling_bookings_without_sort():
    services = PBParamGuardServices(
        booking_items=[
            {"id": "b1", "user_id": "demo-user", "slot": "周三 14:00", "status": "booked"},
        ]
    )

    items = services.list_counseling_bookings("demo-user")

    assert len(items) == 1
    assert items[0]["slot"] == "周三 14:00"


def test_profile_overview_reads_facts_without_sort():
    services = PBParamGuardServices(
        profile_items=[
            {
                "id": "f2",
                "user_id": "demo-user",
                "fact_type": "report_upload",
                "summary": "上传并解析报告：压力评估报告",
                "payload": '{"title":"压力评估报告"}',
                "happened_at": "2026-03-05T09:02:00Z",
            },
            {
                "id": "f1",
                "user_id": "demo-user",
                "fact_type": "mood_checkin",
                "summary": "情绪打卡：焦虑",
                "payload": '{"mood":"焦虑","color":"#fbbf24","note":"临近考试"}',
                "happened_at": "2026-03-05T09:01:00Z",
            },
        ],
        booking_items=[{"id": "b1", "user_id": "demo-user", "slot": "周三 14:00", "status": "booked"}],
    )

    overview = services.get_profile_overview("demo-user")

    assert len(overview["mood_records"]) == 1
    assert len(overview["bookings"]) == 1
    assert len(overview["recent_facts"]) == 2
    assert any("情绪打卡" in text for text in overview["highlights"])
    assert any("咨询预约" in text for text in overview["highlights"])


def test_profile_overview_exposes_scale_fields_from_tool_result():
    services = PBParamGuardServices(
        profile_items=[
            {
                "id": "f3",
                "user_id": "demo-user",
                "fact_type": "tool_result",
                "summary": "PHQ-9 得分 12 分，分层：中度",
                "payload": (
                    '{"tool_id":"tool_scale_assessment","status":"completed","summary":"PHQ-9 得分 12 分，分层：中度",'
                    '"scale_type":"phq9","score":12,"level":"中度","category":"专业心理","recommendation":"建议预约咨询"}'
                ),
                "happened_at": "2026-03-05T09:03:00Z",
            }
        ]
    )

    overview = services.get_profile_overview("demo-user")

    assert len(overview["scale_results"]) == 1
    result = overview["scale_results"][0]
    assert result["scale_type"] == "phq9"
    assert result["score"] == 12
    assert result["level"] == "中度"
    assert result["category"] == "专业心理"
    assert "预约咨询" in str(result["recommendation"])
