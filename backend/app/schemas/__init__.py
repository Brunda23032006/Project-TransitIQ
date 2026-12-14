"""Shared response envelopes used by every router."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """Envelope for every paginated list endpoint."""

    items: list[T]
    total: int = Field(description="Total rows matching the filters, ignoring pagination")
    limit: int
    offset: int
    has_more: bool

    @classmethod
    def build(cls, items: list[T], total: int, limit: int, offset: int) -> "Page[T]":
        return cls(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(items) < total,
        )


class Message(BaseModel):
    detail: str


class ErrorResponse(BaseModel):
    detail: str
