from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import FoodItem, User, ChefProfile
from backend.schemas import FoodCreateIn, FoodUpdateIn
from backend.security import current_user, require_roles
from backend.realtime import manager
router=APIRouter(prefix="/api/menu",tags=["Menu"])

def food_json(f):
    return {"id":f.id,"name":f.name,"category":f.category,"description":f.description,"price":float(f.price),"image_url":f.image_url,"chef_specialization":f.chef_specialization,"stock_qty":f.stock_qty,"is_active":f.is_active,"chef_available":f.chef_available,"is_trending":f.is_trending,"prep_minutes":f.prep_minutes}

@router.get("")
def list_menu(category:str|None=None,search:str|None=None,db:Session=Depends(get_db)):
    q=db.query(FoodItem).filter(FoodItem.is_active==True,FoodItem.chef_available==True,FoodItem.stock_qty>0)
    if category and category.lower()!="all": q=q.filter(FoodItem.category==category)
    if search: q=q.filter(FoodItem.name.ilike(f"%{search.strip()}%"))
    return [food_json(f) for f in q.order_by(FoodItem.is_trending.desc(),FoodItem.name).all()]

@router.get("/all")
def all_menu(db:Session=Depends(get_db),user:User=Depends(require_roles("admin","chef","staff"))):
    return [food_json(f) for f in db.query(FoodItem).order_by(FoodItem.category,FoodItem.name).all()]

@router.post("",status_code=201)
async def create_food(data:FoodCreateIn,db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    f=FoodItem(**data.model_dump()); db.add(f); db.commit(); db.refresh(f)
    await manager.publish({"type":"menu.updated"},roles={"admin","chef","staff","customer"})
    return food_json(f)

@router.patch("/{food_id}")
async def update_food(food_id:int,data:FoodUpdateIn,db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    f=db.get(FoodItem,food_id)
    if not f: raise HTTPException(404,"Food item not found")
    for k,v in data.model_dump(exclude_unset=True).items(): setattr(f,k,v)
    db.commit(); db.refresh(f); await manager.publish({"type":"menu.updated"},roles={"admin","chef","staff","customer"})
    return food_json(f)

@router.delete("/{food_id}")
def deactivate_food(food_id:int,db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    f=db.get(FoodItem,food_id)
    if not f: raise HTTPException(404,"Food item not found")
    f.is_active=False; db.commit(); return {"message":"Menu item deactivated"}
