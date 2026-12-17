from fastapi import APIRouter, Request

from app.errors import ServiceUnavailableError
from app.schemas import AskRequest, AskResponse, HealthResponse
from app.services.qa_service import QAProvider, QAProviderError

router = APIRouter()


def get_qa_provider(request: Request) -> QAProvider:
    return request.app.state.qa_provider


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post("/ask", response_model=AskResponse)
def ask(request: Request, payload: AskRequest) -> AskResponse:
    provider = get_qa_provider(request)

    try:
        return provider.answer(payload.question)
    except QAProviderError as exc:
        raise ServiceUnavailableError(
            detail="AI service unavailable",
        ) from exc
