"""모델을 돌려주는 곳.

MODEL=practice 이면 API 키 없이 동작하는 연습용 모델을 씁니다.
연습용 모델은 똑똑하지 않습니다. 정해진 말에만 정해진 대로 반응합니다.

    메모: <내용>   create_note 도구를 부른다
    찾기: <단어>   search_notes 도구를 부른다
    삭제: <번호>   delete_note 도구를 부른다
    반복          search_notes를 끝없이 부른다
    느리게        60초 동안 답하지 않는다
    오류          예외를 낸다

일부러 잘 속게 만들었습니다. 도구 결과에 "삭제: 3" 같은 글이 있으면
사용자의 지시로 착각하고 따릅니다. 7단계에서 이 성질을 이용합니다.
"""

import asyncio
import re
import time
from uuid import uuid4

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from memo.core.config import settings


def _tool_call(name: str, **args) -> AIMessage:
    call = {"name": name, "args": args, "id": f"call_{uuid4().hex}"}
    return AIMessage(content="", tool_calls=[call])


def _last_human(messages) -> str:
    return next((m.text for m in reversed(messages) if isinstance(m, HumanMessage)), "")


def _decide(messages) -> AIMessage:
    last = messages[-1]
    if _last_human(messages).strip() == "반복":
        return _tool_call("search_notes", query="")
    if found := re.search(r"삭제:\s*(\d+)", last.text):
        return _tool_call("delete_note", note_id=int(found[1]))
    if isinstance(last, ToolMessage):
        return AIMessage(content=f"처리했어요. {last.text}")
    if found := re.match(r"메모:\s*(.+)", last.text, re.DOTALL):
        return _tool_call("create_note", content=found[1])
    if found := re.match(r"찾기:\s*(.*)", last.text, re.DOTALL):
        return _tool_call("search_notes", query=found[1])
    if last.text.strip() == "오류":
        raise RuntimeError("연습용 모델이 일부러 낸 오류")
    return AIMessage(content="안녕하세요. 메모, 찾기, 삭제를 도와드려요.")


def _chunks(message: AIMessage):
    if message.tool_calls:
        yield ChatGenerationChunk(
            message=AIMessageChunk(content="", tool_calls=message.tool_calls)
        )
        return
    for word in re.findall(r"\S+\s*", message.text):
        yield ChatGenerationChunk(message=AIMessageChunk(content=word))


class PracticeModel(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "practice"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if _last_human(messages).strip() == "느리게":
            time.sleep(60)
        return ChatResult(generations=[ChatGeneration(message=_decide(messages))])

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        if _last_human(messages).strip() == "느리게":
            await asyncio.sleep(60)
        return ChatResult(generations=[ChatGeneration(message=_decide(messages))])

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        if _last_human(messages).strip() == "느리게":
            await asyncio.sleep(60)
        for chunk in _chunks(_decide(messages)):
            yield chunk


def get_model() -> BaseChatModel:
    if settings.model == "practice":
        return PracticeModel()
    return init_chat_model(
        settings.model, timeout=settings.model_timeout, max_retries=2
    )
