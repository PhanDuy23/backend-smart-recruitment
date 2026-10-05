from typing import Self

from pydantic import Field

from shared.domain.bases.entity import Entity


class CvLevel(Entity):
    name: str = Field(min_length=1, max_length=50)
    description: str | None = None
    order: int  # used for sorting and comparison (e.g. Fresher=1, Junior=2, ...)

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._name = None
            self._description = None
            self._order = None

        def with_name(self, name: str) -> Self:
            self._name = name
            return self

        def with_description(self, description: str | None) -> Self:
            self._description = description
            return self

        def with_order(self, order: int) -> Self:
            self._order = order
            return self

        def build(self) -> 'CvLevel':
            return CvLevel.model_validate(
                {
                    'id': self._id,
                    'name': self._name,
                    'description': self._description,
                    'order': self._order,
                }
            )
