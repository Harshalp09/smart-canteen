from sqlalchemy import func
from sqlalchemy.orm import Session
from backend.models import Order, OrderItem

def customer_discount(db: Session, customer_id: int) -> float:
    completed = db.query(func.count(Order.id)).filter(Order.customer_id==customer_id, Order.status=="completed").scalar() or 0
    return 0.10 if completed >= 25 else 0.07 if completed >= 12 else 0.05 if completed >= 5 else 0.0

def bestseller_discount(db: Session, food_id: int, qty: int, unit_price: float) -> float:
    sold = db.query(func.coalesce(func.sum(OrderItem.quantity),0)).join(Order, Order.id==OrderItem.order_id).filter(OrderItem.food_id==food_id, Order.status!="cancelled").scalar() or 0
    return round(unit_price*qty*0.05,2) if sold >= 10 else 0.0


def repeat_purchase_discount(db: Session, customer_id: int, food_id: int, qty: int, unit_price: float) -> float:
    previous = db.query(func.count(OrderItem.id)).join(Order, Order.id==OrderItem.order_id).filter(Order.customer_id==customer_id, OrderItem.food_id==food_id, Order.status!="cancelled").scalar() or 0
    return round(unit_price*qty*0.03,2) if previous > 0 else 0.0
