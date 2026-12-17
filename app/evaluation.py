from dataclasses import dataclass

from app.services.qa_service import OfflineQAProvider, QAProvider


@dataclass(frozen=True)
class EvaluationCase:
    question: str
    expected_source_keyword: str


@dataclass(frozen=True)
class EvaluationReport:
    total: int
    passed: int

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0


EVALUATION_CASES = (
    EvaluationCase(
        question="What is FastAPI?",
        expected_source_keyword="FastAPI documentation",
    ),
    EvaluationCase(
        question="What is RAG?",
        expected_source_keyword="RAG overview",
    ),
    EvaluationCase(
        question="What is an LLM?",
        expected_source_keyword="LLM overview",
    ),
)


def evaluate(provider: QAProvider | None = None) -> EvaluationReport:
    qa_provider = provider or OfflineQAProvider()
    passed = 0

    for case in EVALUATION_CASES:
        response = qa_provider.answer(case.question)
        if any(
            case.expected_source_keyword.lower() in source.lower()
            for source in response.sources
        ):
            passed += 1

    return EvaluationReport(total=len(EVALUATION_CASES), passed=passed)


def main() -> int:
    report = evaluate()
    print(
        "Offline QA evaluation: "
        f"{report.passed}/{report.total} passed "
        f"({report.pass_rate:.1%})"
    )
    return 0 if report.pass_rate == 1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
