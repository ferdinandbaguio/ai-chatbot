"""
Tests for the RAG query pipeline.

The LLM is mocked â€” we're testing retrieval quality and prompt construction,
not Groq's response. The rule: if the right sources are retrieved and the
system prompt is built correctly, a real LLM will answer correctly.

Seam: app.services.rag.get_rag_reply()
"""

import pytest
from unittest.mock import AsyncMock

import app.services.vector_store as vs
from app.services.rag import get_rag_reply


@pytest.fixture(autouse=True)
def patch_vector_store(test_collection, monkeypatch):
    """Replace the production ChromaDB collection with the test collection for every test."""
    monkeypatch.setattr(vs, "_get_collection", lambda: test_collection)


@pytest.fixture
def mock_llm(monkeypatch):
    """Replace the real LLM call with a mock that returns a fixed reply."""
    mock = AsyncMock(return_value=("Mock LLM reply.", "conv-test-id"))
    monkeypatch.setattr("app.services.rag.get_chat_reply", mock)
    return mock


async def test_deployment_question_retrieves_deployments_doc(mock_llm):
    """
    Core retrieval test: a deployment question must pull deployments.md.
    If this fails, the embedding model or ChromaDB has a problem.
    """
    reply, conv_id, sources = await get_rag_reply(
        "How do I configure a rolling deployment with health checks?", None
    )

    assert "deployments.md" in sources


async def test_pricing_question_retrieves_pricing_doc(mock_llm):
    """A pricing question must pull pricing.md."""
    reply, conv_id, sources = await get_rag_reply(
        "What does the Growth plan cost per month?", None
    )

    assert "pricing.md" in sources


async def test_system_prompt_contains_retrieved_context(mock_llm):
    """
    The system prompt passed to the LLM must contain the retrieved chunk text.
    This is the grounding guarantee â€” without it the LLM has no docs to cite.
    """
    await get_rag_reply("How do I configure a rolling deployment?", None)

    # Inspect what the mock was called with
    call_kwargs = mock_llm.call_args
    system_prompt = call_kwargs.kwargs.get("system_prompt") or call_kwargs.args[1]

    assert "rolling" in system_prompt.lower()
    assert "[Source:" in system_prompt


async def test_system_prompt_contains_no_hallucination_instruction(mock_llm):
    """
    The system prompt must instruct the LLM to decline out-of-scope questions.
    This is the anti-hallucination contract.
    """
    await get_rag_reply("anything", None)

    call_kwargs = mock_llm.call_args
    system_prompt = call_kwargs.kwargs.get("system_prompt") or call_kwargs.args[1]

    assert "I don't have information about that in the FBB docs" in system_prompt


async def test_conversation_id_is_returned(mock_llm):
    """The pipeline must always return a conversation_id for follow-up messages."""
    _, conv_id, _ = await get_rag_reply("What is FBB?", None)

    assert conv_id is not None
    assert isinstance(conv_id, str)
    assert len(conv_id) > 0


async def test_sources_is_deduplicated(mock_llm):
    """Sources must not contain duplicates even if multiple chunks come from the same doc."""
    _, _, sources = await get_rag_reply("How do I configure a rolling deployment?", None)

    assert len(sources) == len(set(sources))


# â”€â”€ Streaming path tests (Milestone 6 + 7) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

import json
from app.services.rag import stream_rag_reply, NO_INFO_PHRASE


async def _collect_stream(message: str, monkeypatch, stream_mock) -> list[dict]:
    """Run stream_rag_reply with a mocked stream_chat_reply and return parsed events."""
    monkeypatch.setattr("app.services.rag.stream_chat_reply", stream_mock)
    events = []
    async for sse in stream_rag_reply(message, None):
        if sse.startswith("data: "):
            events.append(json.loads(sse[6:]))
    return events


async def test_stream_normal_reply_includes_sources(monkeypatch):
    """Stream done event must include sources when the LLM answered from context."""
    async def _mock(message, system_prompt, conversation_id):
        yield "Deploy using fbb deploy."

    events = await _collect_stream("How do I configure a rolling deployment?", monkeypatch, _mock)
    done = next(e for e in events if e["type"] == "done")

    assert len(done["sources"]) > 0
    assert done["conversation_id"] is not None


async def test_stream_no_info_reply_returns_empty_sources(monkeypatch):
    """Stream done event must have empty sources when the LLM said it doesn't know."""
    async def _mock(message, system_prompt, conversation_id):
        yield NO_INFO_PHRASE

    events = await _collect_stream("What is the weather today?", monkeypatch, _mock)
    done = next(e for e in events if e["type"] == "done")

    assert done["sources"] == []


async def test_stream_done_event_arrives_last(monkeypatch):
    """All token events must arrive before the done event."""
    async def _mock(message, system_prompt, conversation_id):
        yield "Hello"
        yield " world"

    events = await _collect_stream("anything", monkeypatch, _mock)
    types = [e["type"] for e in events]

    assert types[-1] == "done"
    assert types.count("token") == 2

