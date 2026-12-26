import asyncio

import pytest
from langchain_core.messages import HumanMessage, ToolMessage

from memo.agent.llm import PracticeModel


def go(text, tools, **kwargs):
    from memo.agent.loop import run_loop

    return asyncio.run(run_loop(PracticeModel(), tools, [HumanMessage(text)], **kwargs))


def test_도구가_필요_없으면_바로_답한다():
    history = go("안녕", {})
    assert [m.type for m in history] == ["human", "ai"]


def test_도구를_실행하고_결과를_돌려준다():
    saved = []

    async def create_note(content):
        saved.append(content)
        return "1번 메모를 저장했습니다."

    history = go("메모: 우유 사기", {"create_note": create_note})
    assert saved == ["우유 사기"]
    assert [m.type for m in history] == ["human", "ai", "tool", "ai"]
    assert history[2].tool_call_id == history[1].tool_calls[0]["id"], (
        "도구 결과에 호출 ID를 붙여야 합니다"
    )
    assert "저장했습니다" in history[-1].text


def test_없는_도구를_불러도_죽지_않는다():
    history = go("메모: 우유", {})
    assert isinstance(history[2], ToolMessage)
    assert history[-1].type == "ai"


def test_도구가_실패해도_모델에게_알리고_계속한다():
    async def create_note(content):
        raise ValueError("db password is hunter2")

    history = go("메모: 우유", {"create_note": create_note})
    assert history[-1].type == "ai"
    assert "hunter2" not in history[2].text, (
        "예외의 자세한 내용을 모델에게 넘기지 마세요"
    )


def test_끝없이_돌지_않는다():
    from memo.agent.loop import TooManySteps

    count = 0

    async def search_notes(query):
        nonlocal count
        count += 1
        return "없음"

    with pytest.raises(TooManySteps):
        go("반복", {"search_notes": search_notes}, max_steps=3)
    assert count == 3
