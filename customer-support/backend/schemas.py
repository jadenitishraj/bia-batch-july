"""Validate the small JSON bodies before calling a model."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=4000)]


class Message(BaseModel):
    role: Literal['user', 'assistant']
    content: Text


class ChatRequest(BaseModel):
    message: Text
    history: list[Message] = Field(default_factory=list, max_length=10)

    @model_validator(mode='after')
    def complete_turns(self):
        if len(self.history) % 2:
            raise ValueError('History needs complete question and answer pairs.')
        for number, message in enumerate(self.history):
            expected = 'user' if number % 2 == 0 else 'assistant'
            if message.role != expected:
                raise ValueError('History must alternate user and assistant messages.')
        return self


class SpeechRequest(BaseModel):
    text: Text
