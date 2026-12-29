from pydantic import BaseModel, EmailStr, Field
from typing import Literal

class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    password: str = Field(min_length=12, max_length=128)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class PasswordResetRequest(BaseModel):
    email: EmailStr

class PasswordResetIn(BaseModel):
    token: str
    new_password: str = Field(min_length=12, max_length=128)

class StaffCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    role: Literal["chef", "staff"]
    specialization: str = "General"

class FoodCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    category: str = "Other"
    description: str = ""
    price: float = Field(gt=0)
    image_url: str = ""
    chef_specialization: str = "General"
    stock_qty: int = Field(ge=0, le=100000)
    prep_minutes: int = Field(default=15, ge=1, le=240)
    is_trending: bool = False

class FoodUpdateIn(BaseModel):
    name: str | None = None
    category: str | None = None
    description: str | None = None
    price: float | None = Field(default=None, gt=0)
    image_url: str | None = None
    chef_specialization: str | None = None
    stock_qty: int | None = Field(default=None, ge=0)
    is_active: bool | None = None
    is_trending: bool | None = None
    prep_minutes: int | None = Field(default=None, ge=1, le=240)

class OrderLineIn(BaseModel):
    food_id: int
    quantity: int = Field(ge=1, le=30)

class OrderCreateIn(BaseModel):
    items: list[OrderLineIn]
    payment_method: Literal["upi", "card", "wallet", "counter"] = "counter"
    table_code: str | None = None
    special_instructions: str = Field(default="", max_length=500)

class StatusIn(BaseModel):
    status: Literal["preparing", "ready", "completed", "cancelled"]

class AttendanceIn(BaseModel):
    status: Literal["available", "absent", "on_break", "busy"]

class IngredientIn(BaseModel):
    name: str
    unit: str = "unit"
    stock_qty: float = Field(ge=0)
    reorder_level: float = Field(ge=0)
    unit_cost: float = Field(ge=0)

class StockAdjustmentIn(BaseModel):
    quantity: float = Field(gt=0)
    movement_type: Literal["in", "out"]
    note: str = ""

class FeedbackIn(BaseModel):
    food_id: int
    order_id: int | None = None
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)

class AIAskIn(BaseModel):
    question: str = Field(min_length=2, max_length=2000)

class RecipeLineIn(BaseModel):
    ingredient_id: int
    quantity_required: float = Field(gt=0)

class RecipeUpdateIn(BaseModel):
    ingredients: list[RecipeLineIn]
