"""Chat messages and request fields."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StrictBool, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class ChatMessage(BaseModel):
    role: Literal['user', 'assistant']
    content: Annotated[str, StringConstraints(min_length=1, max_length=60000)]


class ChatRequest(BaseModel):
    message: Text
    voice: StrictBool = False
    history: list[ChatMessage] = Field(default_factory=list, max_length=10)

    @model_validator(mode='after')
    def check_history(self):
        if sum(len(item.content) for item in self.history) > 60000:
            raise ValueError('Start a new chat: conversation context is too long.')
        for index, item in enumerate(self.history):
            expected = 'user' if index % 2 == 0 else 'assistant'
            if item.role != expected:
                raise ValueError('History must contain user and assistant pairs.')
        if len(self.history) % 2:
            raise ValueError('History must contain complete conversation turns.')
        return self
