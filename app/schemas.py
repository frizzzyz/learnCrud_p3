from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, EmailStr, Field, field_validator

from .models import ItemCondition, Role


def _clean_name(value: str) -> str:
    value = value.strip()
    if len(value) < 2:
        raise ValueError("Nama minimal 2 karakter.")
    return value


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value)


class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value)


class ItemIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    category_id: int = Field(gt=0)
    code: str | None = Field(default=None, max_length=40)
    stock_total: int = Field(ge=0, le=100000)
    condition: ItemCondition = ItemCondition.baik
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class LoanLineIn(BaseModel):
    item_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1000)


class LoanIn(BaseModel):
    loan_date: dt.date
    return_date: dt.date
    lines: list[LoanLineIn] = Field(min_length=1, max_length=30)


class DecisionIn(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=500)


class ReturnLineIn(BaseModel):
    item_id: int = Field(gt=0)
    condition: ItemCondition


class ReturnIn(BaseModel):
    lines: list[ReturnLineIn] = Field(default_factory=list)


class UserIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str | None = Field(default=None, min_length=8, max_length=256)
    role: Role = Role.member
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value)
