import secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from backend.database import get_db
from backend.models import FoodItem, Order, OrderItem, User, Ingredient, RecipeIngredient, StockMovement, Payment
from backend.schemas import OrderCreateIn, StatusIn
from backend.security import current_user, require_roles
from backend.services.discounts import customer_discount, bestseller_discount, repeat_purchase_discount
from backend.realtime import manager
router=APIRouter(prefix="/api/orders",tags=["Orders"])

def serialize_order(o):
    return {"id":o.id,"token":o.token,"customer_id":o.customer_id,"status":o.status,"subtotal":float(o.subtotal),"discount":float(o.discount),"total":float(o.total),"payment_method":o.payment_method,"payment_status":o.payment_status,"table_code":o.table_code,"special_instructions":o.special_instructions,"created_at":o.created_at.isoformat(),"items":[{"food_id":i.food_id,"name":i.food_name,"quantity":i.quantity,"price":float(i.unit_price)} for i in o.items]}


@router.post("/quote")
def quote_order(data:OrderCreateIn,db:Session=Depends(get_db),user:User=Depends(require_roles("customer"))):
    if not data.items: raise HTTPException(400,"Your cart is empty")
    subtotal=0.0; best=0.0; repeat=0.0
    for line in data.items:
        food=db.get(FoodItem,line.food_id)
        if not food or not food.is_active or not food.chef_available or food.stock_qty<line.quantity: raise HTTPException(409,f"{food.name if food else 'A selected dish'} is unavailable")
        subtotal+=float(food.price)*line.quantity; best+=bestseller_discount(db,food.id,line.quantity,float(food.price)); repeat+=repeat_purchase_discount(db,user.id,food.id,line.quantity,float(food.price))
    loyalty=round(subtotal*customer_discount(db,user.id),2); discount=round(min(subtotal,loyalty+best+repeat),2)
    return {"subtotal":round(subtotal,2),"loyalty_discount":loyalty,"bestseller_discount":round(best,2),"repeat_purchase_discount":round(repeat,2),"discount":discount,"total":round(subtotal-discount,2),"savings_label":"You save" if discount else "No discount currently applies"}

@router.post("",status_code=201)
async def create_order(data:OrderCreateIn,db:Session=Depends(get_db),user:User=Depends(require_roles("customer"))):
    if not data.items: raise HTTPException(400,"Your cart is empty")
    if len(data.items)>30: raise HTTPException(400,"Too many distinct items")
    subtotal=0.0; best_discount=0.0; repeat_discount=0.0; lines=[]
    for line in data.items:
        food=db.query(FoodItem).filter(FoodItem.id==line.food_id).with_for_update().first()
        if not food or not food.is_active or not food.chef_available or food.stock_qty<line.quantity:
            raise HTTPException(409,f"{food.name if food else 'A selected dish'} is currently unavailable")
        # Check recipe ingredients before committing the order.
        recipe=db.query(RecipeIngredient).filter(RecipeIngredient.food_id==food.id).all()
        for ri in recipe:
            ingredient=db.query(Ingredient).filter(Ingredient.id==ri.ingredient_id).with_for_update().first()
            needed=float(ri.quantity_required)*line.quantity
            if not ingredient or float(ingredient.stock_qty)<needed:
                raise HTTPException(409,f"{food.name} is unavailable because an ingredient is out of stock")
        subtotal += float(food.price)*line.quantity
        best_discount += bestseller_discount(db,food.id,line.quantity,float(food.price))
        repeat_discount += repeat_purchase_discount(db,user.id,food.id,line.quantity,float(food.price))
        lines.append((food,line.quantity,recipe))
    loyalty=round(subtotal*customer_discount(db,user.id),2)
    discount=round(min(subtotal,loyalty+best_discount+repeat_discount),2)
    order=Order(token="SC-"+secrets.token_hex(3).upper(),customer_id=user.id,table_code=data.table_code,status="pending",subtotal=subtotal,discount=discount,total=round(subtotal-discount,2),payment_method=data.payment_method,payment_status="pending",special_instructions=data.special_instructions)
    for food,qty,recipe in lines:
        order.items.append(OrderItem(food_id=food.id,food_name=food.name,quantity=qty,unit_price=food.price))
        food.stock_qty-=qty
        for ri in recipe:
            ingredient=db.query(Ingredient).filter(Ingredient.id==ri.ingredient_id).with_for_update().first()
            used=float(ri.quantity_required)*qty; ingredient.stock_qty=float(ingredient.stock_qty)-used
            db.add(StockMovement(ingredient_id=ingredient.id,user_id=user.id,movement_type="out",quantity=used,note=f"Order {order.token}"))
    db.add(order); db.flush()
    db.add(Payment(order_id=order.id,amount=order.total,method=data.payment_method,status="pending"))
    db.commit(); db.refresh(order)
    event={"type":"order.created","order":{"id":order.id,"token":order.token,"status":order.status,"customer_id":user.id,"total":float(order.total)}}
    await manager.publish(event,roles={"admin","chef"},user_ids={user.id})
    return {**serialize_order(order),"loyalty_discount":loyalty,"bestseller_discount":round(best_discount,2),"repeat_purchase_discount":round(repeat_discount,2),"message":"Order created. Payment is pending; counter orders can be paid at collection. Online payments require Razorpay configuration."}

@router.post("/{order_id}/cancel")
def cancel_customer_order(order_id:int,db:Session=Depends(get_db),user:User=Depends(require_roles("customer"))):
    order=db.get(Order,order_id)
    if not order or order.customer_id!=user.id: raise HTTPException(404,"Order not found")
    if order.status!="pending" or order.payment_status=="paid": raise HTTPException(409,"Only unpaid pending orders can be cancelled by the customer")
    for item in order.items:
        food=db.get(FoodItem,item.food_id)
        if food:
            food.stock_qty+=item.quantity
            for recipe in db.query(RecipeIngredient).filter(RecipeIngredient.food_id==food.id).all():
                ingredient=db.get(Ingredient,recipe.ingredient_id)
                if ingredient:
                    restored=float(recipe.quantity_required)*item.quantity
                    ingredient.stock_qty=float(ingredient.stock_qty)+restored
                    db.add(StockMovement(ingredient_id=ingredient.id,user_id=user.id,movement_type="in",quantity=restored,note=f"Customer cancelled {order.token}"))
    order.status="cancelled"; order.payment_status="cancelled"; db.commit()
    return {"message":"Order cancelled and stock restored","order_id":order.id}

@router.get("")
def list_orders(db:Session=Depends(get_db),user:User=Depends(current_user)):
    q=db.query(Order).options(joinedload(Order.items))
    if user.role=="customer": q=q.filter(Order.customer_id==user.id)
    elif user.role=="chef": q=q.filter(Order.status.in_(["pending","preparing"]))
    elif user.role=="staff": q=q.filter(Order.status=="ready")
    elif user.role!="admin": raise HTTPException(403,"Role not permitted")
    return [serialize_order(o) for o in q.order_by(Order.created_at.desc()).limit(150).all()]

@router.patch("/{order_id}/status")
async def update_status(order_id:int,data:StatusIn,db:Session=Depends(get_db),user:User=Depends(require_roles("admin","chef","staff"))):
    order=db.get(Order,order_id)
    if not order: raise HTTPException(404,"Order not found")
    allowed={"chef":{"pending":{"preparing","cancelled"},"preparing":{"ready"}},"staff":{"ready":{"completed"}},"admin":{"pending":{"preparing","cancelled"},"preparing":{"ready","cancelled"},"ready":{"completed","cancelled"}}}
    if data.status not in allowed.get(user.role,{}).get(order.status,set()): raise HTTPException(403,f"{user.role} cannot change {order.status} to {data.status}")
    if data.status=="cancelled":
        for item in order.items:
            food=db.get(FoodItem,item.food_id)
            if food:
                food.stock_qty+=item.quantity
                for recipe in db.query(RecipeIngredient).filter(RecipeIngredient.food_id==food.id).all():
                    ingredient=db.get(Ingredient,recipe.ingredient_id)
                    if ingredient:
                        restored=float(recipe.quantity_required)*item.quantity
                        ingredient.stock_qty=float(ingredient.stock_qty)+restored
                        db.add(StockMovement(ingredient_id=ingredient.id,user_id=user.id,movement_type="in",quantity=restored,note=f"Cancelled order {order.token}"))
        order.payment_status="refund_required" if order.payment_status=="paid" else "cancelled"
    order.status=data.status; db.commit()
    event={"type":"order.updated","order":{"id":order.id,"token":order.token,"status":order.status,"customer_id":order.customer_id}}
    await manager.publish(event,roles={"admin","chef","staff"},user_ids={order.customer_id})
    return {"id":order.id,"token":order.token,"status":order.status}

@router.post("/{order_id}/pay-at-counter")
def pay_counter(order_id:int,db:Session=Depends(get_db),user:User=Depends(require_roles("staff","admin"))):
    order=db.get(Order,order_id)
    if not order: raise HTTPException(404,"Order not found")
    if order.payment_method!="counter": raise HTTPException(400,"This order is not a counter payment")
    order.payment_status="paid"
    payment=db.query(Payment).filter(Payment.order_id==order.id).order_by(Payment.id.desc()).first()
    if payment: payment.status="paid"
    db.commit(); return {"message":"Counter payment recorded","order_id":order.id}
