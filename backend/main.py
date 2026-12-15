from collections import defaultdict
from fastapi import FastAPI, Depends, Query, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import IntegrityError

from database import Base, get_db, engine
import models, schemas

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Inventory & Order Management API")

@app.get("/")
def home():
    {"message" : "Inventory Management API is running", "docs":"/docs"}

# ------------------------------ Category -------------------------------

@app.post("/categories", response_model=schemas.CategoryOut, status_code=201)
def create_category(payload : schemas.CategoryCreate , db : Session = Depends(get_db)):
    category = models.Category(name = payload.name.strip())
    db.add(category)
    try:
        db.commit()
        db.refresh(category)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Category name already exists")
    return category

@app.get("/categories", response_model = list[schemas.CategoryOut])
def list_category(db : Session = Depends(get_db)):
    return db.scalars(select(models.Category).order_by(models.Category.name)).all()

@app.delete("/categories/{category_id}")
def delete_category(category_id : int , db : Session = Depends(get_db)):
    category = db.get(models.Category, category_id)
    if not category:
        raise HTTPException(404, "Category not found")
    if category.products:
        raise HTTPException(409, "Cannot delete a category that still has products")
    db.delete(category)
    db.commit()
    return {"message": "Category Deleted"}

# -------------------------------- Products ----------------------------------------

@app.post("/products", response_model=schemas.ProductOut, status_code = 201)
def create_product(payload : schemas.ProductCreate , db : Session = Depends(get_db)):
    if not db.get(models.Category, payload.category_id):
        raise HTTPException(404, "Category does not exist")
    product = models.Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product

@app.get("/products", response_model= list[schemas.ProductOut])
def list_products(
    search : str | None = None,
    category_id : int | None = None,
    low_stock : bool = False,
    db : Session = Depends(get_db)
):
    stmt = select(models.Product).options(joinedload(models.Product.category))
    if search:
        stmt = stmt.where(models.Product.name.ilike(f'%{search}%'))
    if category_id:
        stmt = stmt.where(models.Product.category_id == category_id)
    if low_stock:
        stmt = stmt.where(models.Product.stock <= 5)
    return db.scalars(stmt.order_by(models.Product.id.desc())).unique().all()

@app.get("/products/{product_id}", response_model = schemas.ProductOut)
def get_product(product_id : int , db : Session = Depends(get_db)):
    product = db.scalar(
        select(models.Product)
        .options(joinedload(models.Product.category))
        .where(models.Product.id == product_id)
    )
    if not product:
        raise HTTPException(404, "Product does not exist")
    return product

@app.put("/products/{product_id}", response_model = schemas.ProductOut)
def update_product(product_id : int, payload : schemas.ProductUpdate , db : Session = Depends(get_db)):
    product = db.get(models.Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    if not db.get(models.Category, payload.category_id):
        raise HTTPException(404, "Category not found")
    for key, value in payload.model_dump().Items():
        setattr(product, key, value)

    db.commit()
    db.refresh(product)
    return product

@app.delete("/products/{product_id}")
def delete_product(product_id : int, db: Session = Depends(get_db)):
    product = db.get(models.Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    if product.order_items:
        raise HTTPException(409, "Cannot delete a product that appears in some order")
    db.delete(product)
    db.commit()
    return {"message":"Product Deleted"}

# ----------------------------- Customers -----------------------------

@app.post("/customers", response_model = schemas.CustomerOut)
def create_customer(payload : schemas.CustomerCreate, db : Session = Depends(get_db)):
    customer = models.Customer(**payload.model_dump())
    db.add(customer)
    try:
        db.commit()
        db.refresh(customer)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Customer with this email already exist")
    return customer

@app.get("/customers", response_model = list[schemas.CustomerOut])
def list_customer(search : str | None = None, db : Session = Depends(get_db)):
    stmt = select(models.Customer)
    if search:
        stmt = stmt.where(models.Customer.name.ilike(f'%{search}%'))
    return db.scalars(stmt.order_by(models.Customer.id.desc())).all()

@app.get("/customers/{customer_id}/orders" , response_model=list[schemas.OrderOut])
def customer_orders(customer_id : int , db : Session = Depends(get_db)):
    if not db.get(models.Customer, customer_id):
        raise HTTPException(404, "Customer not found")
    stmt = (
        select(models.Order)
        .options(joinedload(models.Order.items))
        .where(models.Order.customer_id == customer_id)
        .order_by(models.Order.id.desc())
    )
    return db.scalars(stmt).unique().all()

# ----------------------------- Orders --------------------------------

@app.post("/orders", response_model = schemas.OrderOut, status_code=201)
def create_order(payload : schemas.OrderCreate, db : Session = Depends(get_db)):
    if not db.get(models.Customer, payload.customer_id):
        raise HTTPException(404, "Customer not found")

    # Creating a default dict with a new key having value as 0
    quantities = defaultdict(int)
    for item in payload.items:
        quantities[item.product_id] = quantities[item.product_id] + item.quantity

    try:
        order = models.Order(customer_id = payload.customer_id , status="Placed", total_amount=0)
        db.add(order)
        db.flush()

        total = 0.0
        for product_id, quantity in quantities.items():
            product = db.scalar(
                select(models.Product)
                .where(models.Product.id == product_id)
                .with_for_update()
            )

            if not product:
                raise HTTPException(404, f"Product {product_id} not found")
            if product.stock < quantity:
                raise HTTPException(400, f"Not enough stock for {product.name}. Available : {product.stock}")

            product.stock = product.stock - quantity
            total = total + (product.price * quantity)
            order.items.append(
                models.OrderItem(
                    product_id = product.id,
                    quantity = quantity,
                    unit_price = product.price
                )
            )

        order.total_amount = round(total, 2)
        db.commit()
        db.refresh(order)
        return order

    except Exception:
        db.rollback()
        raise

@app.get("/orders", response_model=list[schemas.OrderOut])
def list_orders(db : Session = Depends(get_db)):
    stmt = select(models.Order).options(joinedload(models.Order.items)).order_by(models.Order.id.desc())
    return db.scalars(stmt).unique().all()

@app.get("/orders/{order_id}", response_model = list[schemas.OrderOut])
def get_orders(order_id : int, db: Session = Depends(get_db)):
    stmt = (
        select(models.Order)
        .options(joinedload(models.Order.items))
        .where(models.Order.id == order_id)
    )
    order = db.scalar(stmt)
    if not order:
        raise HTTPException(404, "Order not found")
    return order

@app.put("/orders/{order_id}", response_model = schemas.OrderOut)
def update_order(order_id : int, payload : schemas.StatusUpdate, db : Session = Depends(get_db)):
    allowed = {"Placed", "Processing", "Shippped", "Delivered", "Cancelled"}
    if payload.status not in allowed:
        raise HTTPException(404, f"Status must be among : {', '.join(sorted(allowed))}")

    order = db.scalar(
        select(models.Order)
        .options(joinedload(models.Order.items))
        .where(models.Order.id == order_id)
    )

    if not order:
        raise HTTPException(404, "Order not found")
    if order.status == "Cancelled":
        raise HTTPException(409, "Cancelled orders cannot be changed")
    if payload.status == "Cancelled":
        for item in order.items:
            product = db.scalar(
                select(models.Product)
                .where(models.Product.id == item.product_id).with_for_update()
            )
            if product:
                product.stock = product.stock + item.quantity

    order.status = payload.status
    db.commit()
    db.refresh(order)
    return order

# ----------------------------- Dashboard -----------------------------

@app.get("/dashboard/summary")
def dashboard_summary(db : Session = Depends(get_db)):
    total_products = db.scalar(select(func.count(models.Product.id))) or 0
    total_customers = db.scalar(select(func.count(models.Customer.id))) or 0
    total_orders = db.scalar(select(func.count(models.Order.id))) or 0
    revenue = db.scalar(
        select(func.coalesce(func.sum(models.Order.total_amount), 0))
        .where(models.Order.status != "Cancelled")
    ) or 0
    low_stock = db.scalars(
        select(models.Product).where(models.Product.stock <= 5).order_by(models.Product.stock)
    ).all()

    return {
        "total_products" : total_products,
        "total_customers" : total_customers,
        "total_orders" : total_orders,
        "revenue" : round(float(revenue), 2),
        "low_stock_product" : [
            {"id": p.id, "name": p.name, "stock": p.stock} for p in low_stock
        ]
    }

@app.get("/dashboard/monthly-sales")
def monthly_sales(db : Session = Depends(get_db)):
    rows = db.execute(
        select(func.to_char(models.Order.order_date, "YYYY-MM").label("month"),
               func.sum(models.Order.total_amount).label("revenue"))
        .where(models.Order.status != "Cancelled").group_by('month').order_by('month')
    ).all()

    return [{"month": r.month, "revenue": float(r.revenue)} for r in rows]