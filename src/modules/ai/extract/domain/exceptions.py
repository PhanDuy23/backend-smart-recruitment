class ExtractionError(Exception):
    """Safe extraction error without provider payload or CV content."""


class ExtractionConfigError(ExtractionError):
    pass


class ExtractionInputError(ExtractionError):
    pass


class ExtractionUnavailableError(ExtractionError):
    pass


class ExtractionTimeoutError(ExtractionError):
    pass


class ExtractionOutputError(ExtractionError):
    pass
