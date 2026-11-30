"""Domain error dùng chung cho recruitment module."""


class JdError(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail
        super().__init__(detail)
