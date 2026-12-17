class AppError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


class BadRequestError(AppError):
    def __init__(self, detail: str = "Bad request") -> None:
        super().__init__(status_code=400, detail=detail)


class UnprocessableRequestError(AppError):
    def __init__(self, detail: str = "Request cannot be processed") -> None:
        super().__init__(status_code=422, detail=detail)


class InternalServerError(AppError):
    def __init__(self, detail: str = "Internal server error") -> None:
        super().__init__(status_code=500, detail=detail)


class ServiceUnavailableError(AppError):
    def __init__(self, detail: str = "Service unavailable") -> None:
        super().__init__(status_code=503, detail=detail)
