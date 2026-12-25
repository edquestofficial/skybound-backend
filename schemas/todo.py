from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CreateTodo(BaseModel):
    todo: str = Field(min_length=1)
    status: str = Field(min_length=1)
    date: Date

    model_config = ConfigDict(extra="forbid")

    @field_validator("todo", "status")
    @classmethod
    def require_non_empty_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value


class UpdateTodo(BaseModel):
    todo: str | None = Field(default=None, min_length=1)
    status: str | None = Field(default=None, min_length=1)
    date: Date | None = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("todo", "status")
    @classmethod
    def require_non_empty_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @model_validator(mode="after")
    def require_update_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self