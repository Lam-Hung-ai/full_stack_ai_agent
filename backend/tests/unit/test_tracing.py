"""Langfuse receives numbers, not chat content (LANGFUSE_MASK_CONTENT)."""

from app.modules.ai.observability.tracing import MASKED, mask_content


def test_content_is_masked_and_absence_kept():
    assert mask_content(data={"messages": ["Chào"]}) == MASKED
    assert mask_content(data="câu trả lời") == MASKED
    assert mask_content(data=None) is None
