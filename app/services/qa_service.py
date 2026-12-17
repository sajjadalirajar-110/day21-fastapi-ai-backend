from typing import Protocol

from app.schemas import AskResponse


class QAProviderError(Exception):
    """Raised when a QA provider cannot produce an answer."""


class QAProvider(Protocol):
    def answer(self, question: str) -> AskResponse:
        """Return an answer for a validated question."""


class OfflineQAProvider:
    """Deterministic provider for local demos and tests."""

    model = "offline-mock-v1"
    known_answers = {
        "what is fastapi?": (
            "FastAPI is a Python web framework for building APIs with "
            "type hints, automatic validation, and generated documentation.",
            ["offline sample: FastAPI documentation"],
        ),
        "what is rag?": (
            "RAG, or retrieval-augmented generation, retrieves relevant "
            "source passages before an LLM generates an answer.",
            ["offline sample: RAG overview"],
        ),
        "what is an llm?": (
            "An LLM is a large language model trained to understand and "
            "generate language from patterns learned in data.",
            ["offline sample: LLM overview"],
        ),
    }

    def answer(self, question: str) -> AskResponse:
        normalized_question = question.strip().lower()
        answer, sources = self.known_answers.get(
            normalized_question,
            (
                "This offline mock only knows the bundled sample questions.",
                [],
            ),
        )

        return AskResponse(
            answer=answer,
            sources=sources,
            model=self.model,
            usage={
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
        )
