from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, EmailStr

class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)

class CategoryOut(ORMModel):
    id: int
    name: str

class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    price: float = Field(ge=0)
    stock: int = Field(ge=0)
    category_id: int

class ProductUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    price: float = Field(ge=0)
    stock: int = Field(ge=0)
    category_id: int

class ProductOut(ORMModel):
    id: int
    name: str
    description: str | None
    price: float
    stock: int
    category_id: int
    category: CategoryOut

class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    phone: str | None = None

class CustomerOut(ORMModel):
    id: int
    name: str
    email: str
    phone: str | None

class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)

class OrderCreate(BaseModel):
    customer_id: int
    items: list[OrderItemCreate] = Field(min_length=1)

class OrderItemOut(ORMModel):
    id: int
    product_id: int
    quantity: int
    unit_price: float

class OrderOut(ORMModel):
    id: int
    customer_id: int
    order_date: datetime
    status: str
    total_amount: float
    items: list[OrderItemOut]

class StatusUpdate(BaseModel):
    status: str