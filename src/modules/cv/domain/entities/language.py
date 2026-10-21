from typing import Self

from pydantic import Field

from shared.domain.bases.entity import Entity


class Language(Entity):
    name: str = Field(min_length=1, max_length=100)
    code: str | None = Field(default=None, max_length=20)

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()

            self._name = None
            self._code = None

        def with_name(self, name: str) -> Self:
            self._name = name
            return self

        def with_code(self, code: str | None) -> Self:
            self._code = code
            return self

        def build(self) -> 'Language':
            return Language.model_validate(
                {
                    'id': self._id,
                    'name': self._name,
                    'code': self._code,
                }
            )
