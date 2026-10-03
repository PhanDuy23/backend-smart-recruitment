from abc import ABC, abstractmethod
from typing import Any


class CommandHandler[TCommand, TResult](ABC):
    """Base class for all use case command handlers.

    Type parameters:
        TCommand: The input command/DTO type.
        TResult:  The output type (typically Result[T, Error]).

    Usage:
        class CreateUserHandler(CommandHandler[CreateUserCommand, Result[User, Error]]):
            async def handle(self, command: CreateUserCommand) -> Result[User, Error]:
                ...
    """

    @abstractmethod
    async def handle(self, command: TCommand) -> TResult:
        pass
