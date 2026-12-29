from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from backend.database import get_db
from backend.models import ChefProfile, FoodItem, Order, User, Ingredient, StockMovement, AuditLog, RecipeIngredient
from backend.schemas import AttendanceIn, StaffCreateIn, IngredientIn, StockAdjustmentIn, RecipeUpdateIn
from backend.security import current_user, require_roles, hash_password
from backend.services.availability import refresh_food_availability
from backend.realtime import manager
router=APIRouter(prefix="/api/operations",tags=["Operations"])

@router.get("/chefs")
def chefs(db:Session=Depends(get_db),user:User=Depends(require_roles("admin","chef"))):
    q=db.query(ChefProfile,User).join(User,User.id==ChefProfile.user_id)
    if user.role=="chef": q=q.filter(User.id==user.id)
    return [{"id":c.id,"user_id":u.id,"name":u.name,"specialization":c.specialization,"status":c.attendance_status,"is_on_break":c.is_on_break} for c,u in q.all()]

@router.patch("/chefs/{chef_id}/attendance")
async def attendance(chef_id:int,data:AttendanceIn,db:Session=Depends(get_db),user:User=Depends(require_roles("admin","chef"))):
    chef=db.get(ChefProfile,chef_id)
    if not chef: raise HTTPException(404,"Chef not found")
    if user.role=="chef" and chef.user_id!=user.id: raise HTTPException(403,"You can update only your own attendance")
    chef.attendance_status=data.status; chef.is_on_break=(data.status=="on_break")
    db.commit(); refresh_food_availability(db)
    await manager.publish({"type":"chef.attendance.updated","chef_id":chef.id,"status":chef.attendance_status},roles={"admin","chef","customer"})
    return {"chef_id":chef.id,"status":chef.attendance_status}

@router.get("/analytics")
def analytics(db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    total=db.query(func.count(Order.id)).scalar() or 0
    revenue=db.query(func.coalesce(func.sum(Order.total),0)).filter(Order.status!="cancelled",Order.payment_status=="paid").scalar() or 0
    active=db.query(func.count(Order.id)).filter(Order.status.in_(["pending","preparing","ready"])).scalar() or 0
    customers=db.query(func.count(User.id)).filter(User.role=="customer",User.is_active==True).scalar() or 0
    return {"total_orders":total,"revenue":float(revenue),"active_orders":active,"customers":customers,"pending":db.query(func.count(Order.id)).filter(Order.status=="pending").scalar() or 0,"preparing":db.query(func.count(Order.id)).filter(Order.status=="preparing").scalar() or 0,"ready":db.query(func.count(Order.id)).filter(Order.status=="ready").scalar() or 0,"completed":db.query(func.count(Order.id)).filter(Order.status=="completed").scalar() or 0}

@router.get("/users")
def users(db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    return [{"id":u.id,"name":u.name,"email":u.email,"phone":u.phone,"role":u.role,"is_active":u.is_active,"created_at":u.created_at.isoformat()} for u in db.query(User).order_by(User.created_at.desc()).all()]

@router.post("/users",status_code=201)
def create_staff(data:StaffCreateIn,db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    if db.query(User).filter(User.email==data.email.lower()).first(): raise HTTPException(409,"Email already registered")
    u=User(name=data.name,email=data.email.lower(),password_hash=hash_password(data.password),role=data.role)
    db.add(u); db.flush()
    if data.role=="chef": db.add(ChefProfile(user_id=u.id,specialization=data.specialization,attendance_status="absent"))
    db.add(AuditLog(actor_id=user.id,action="user.created",entity_type="user",entity_id=str(u.id),details=f"role={u.role}"))
    db.commit(); return {"id":u.id,"name":u.name,"email":u.email,"role":u.role}

@router.patch("/users/{user_id}/active")
def toggle_user(user_id:int,active:bool,db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    target=db.get(User,user_id)
    if not target: raise HTTPException(404,"User not found")
    if target.id==user.id: raise HTTPException(400,"You cannot deactivate your own account")
    target.is_active=active; db.commit(); return {"id":target.id,"is_active":target.is_active}

@router.get("/inventory")
def inventory(db:Session=Depends(get_db),user:User=Depends(require_roles("admin","staff","chef"))):
    rows=db.query(Ingredient).order_by(Ingredient.name).all()
    return [{"id":x.id,"name":x.name,"unit":x.unit,"stock_qty":float(x.stock_qty),"reorder_level":float(x.reorder_level),"unit_cost":float(x.unit_cost),"low_stock":float(x.stock_qty)<=float(x.reorder_level)} for x in rows]

@router.post("/inventory",status_code=201)
def create_ingredient(data:IngredientIn,db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    if db.query(Ingredient).filter(Ingredient.name==data.name).first(): raise HTTPException(409,"Ingredient already exists")
    x=Ingredient(**data.model_dump()); db.add(x); db.flush()
    if data.stock_qty: db.add(StockMovement(ingredient_id=x.id,user_id=user.id,movement_type="in",quantity=data.stock_qty,note="Opening stock"))
    db.commit(); return {"id":x.id,"name":x.name}

@router.post("/inventory/{ingredient_id}/adjust")
def adjust_stock(ingredient_id:int,data:StockAdjustmentIn,db:Session=Depends(get_db),user:User=Depends(require_roles("admin","staff"))):
    x=db.get(Ingredient,ingredient_id)
    if not x: raise HTTPException(404,"Ingredient not found")
    new=float(x.stock_qty)+(data.quantity if data.movement_type=="in" else -data.quantity)
    if new<0: raise HTTPException(409,"Insufficient stock")
    x.stock_qty=new; db.add(StockMovement(ingredient_id=x.id,user_id=user.id,movement_type=data.movement_type,quantity=data.quantity,note=data.note)); db.commit()
    return {"id":x.id,"stock_qty":float(x.stock_qty)}

@router.get("/low-stock")
def low_stock(db:Session=Depends(get_db),user:User=Depends(require_roles("admin","staff"))):
    rows=db.query(Ingredient).filter(Ingredient.stock_qty<=Ingredient.reorder_level).all()
    return [{"id":x.id,"name":x.name,"stock_qty":float(x.stock_qty),"reorder_level":float(x.reorder_level),"unit":x.unit} for x in rows]

@router.get("/recipes/{food_id}")
def get_recipe(food_id:int,db:Session=Depends(get_db),user:User=Depends(require_roles("admin","chef"))):
    food=db.get(FoodItem,food_id)
    if not food: raise HTTPException(404,"Food item not found")
    rows=db.query(RecipeIngredient,Ingredient).join(Ingredient,Ingredient.id==RecipeIngredient.ingredient_id).filter(RecipeIngredient.food_id==food_id).all()
    return [{"ingredient_id":i.id,"name":i.name,"unit":i.unit,"quantity_required":float(r.quantity_required)} for r,i in rows]

@router.put("/recipes/{food_id}")
def save_recipe(food_id:int,data:RecipeUpdateIn,db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    food=db.get(FoodItem,food_id)
    if not food: raise HTTPException(404,"Food item not found")
    db.query(RecipeIngredient).filter(RecipeIngredient.food_id==food_id).delete()
    for line in data.ingredients:
        if not db.get(Ingredient,line.ingredient_id): raise HTTPException(404,f"Ingredient {line.ingredient_id} not found")
        db.add(RecipeIngredient(food_id=food_id,ingredient_id=line.ingredient_id,quantity_required=line.quantity_required))
    db.commit(); return {"message":"Recipe saved","food_id":food_id,"ingredient_count":len(data.ingredients)}

@router.get("/staff-stats")
def staff_stats(db:Session=Depends(get_db),user:User=Depends(require_roles("admin","staff"))):
    from datetime import datetime, time, timedelta
    start=datetime.combine(datetime.utcnow().date(),time.min)
    ready=db.query(func.count(Order.id)).filter(Order.status=="ready").scalar() or 0
    completed=db.query(func.count(Order.id)).filter(Order.status=="completed",Order.created_at>=start).scalar() or 0
    return {"ready_for_delivery":ready,"completed_today":completed}
