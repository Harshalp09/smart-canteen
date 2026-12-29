from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
import httpx
from backend.config import settings
from backend.database import get_db
from backend.models import FoodItem, Order, OrderItem, User, Ingredient
from backend.schemas import AIAskIn
from backend.security import require_roles
router=APIRouter(prefix="/api/ai",tags=["AI assistant & analytics"])

def business_context(db):
    top=db.query(OrderItem.food_name,func.sum(OrderItem.quantity).label("qty")).join(Order,Order.id==OrderItem.order_id).filter(Order.status!="cancelled").group_by(OrderItem.food_name).order_by(func.sum(OrderItem.quantity).desc()).limit(8).all()
    active=db.query(func.count(Order.id)).filter(Order.status.in_(["pending","preparing","ready"])).scalar() or 0
    low=db.query(Ingredient).filter(Ingredient.stock_qty<=Ingredient.reorder_level).all()
    return {"top_selling_dishes":[{"name":n,"units_sold":int(q)} for n,q in top],"active_orders":active,"low_stock_ingredients":[{"name":x.name,"stock":float(x.stock_qty),"reorder_level":float(x.reorder_level)} for x in low]}

@router.get("/insights")
def insights(db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    context=business_context(db)
    traffic="high" if context["active_orders"]>=25 else "medium" if context["active_orders"]>=10 else "low"
    rec=[]
    if context["top_selling_dishes"]: rec.append(f"Monitor stock and preparation capacity for {context['top_selling_dishes'][0]['name']}, currently the best seller.")
    if context["low_stock_ingredients"]: rec.append(f"Reorder {len(context['low_stock_ingredients'])} ingredient(s) at or below their reorder level.")
    if not rec: rec.append("Collect more order and inventory history to improve demand planning.")
    return {"traffic_level":traffic,"active_orders":context["active_orders"],"top_dishes":context["top_selling_dishes"],"low_stock":context["low_stock_ingredients"],"recommendations":rec,"ai_provider_enabled":bool(settings.ai_api_key),"note":"When AI_API_KEY is configured, /ask uses your configured OpenAI-compatible model. These operational metrics are computed from your database."}

@router.get("/recommendations")
def recommendations(db:Session=Depends(get_db),user:User=Depends(require_roles("customer"))):
    bought=db.query(OrderItem.food_id,func.sum(OrderItem.quantity).label("qty")).join(Order,Order.id==OrderItem.order_id).filter(Order.customer_id==user.id).group_by(OrderItem.food_id).all()
    bought_ids={r[0] for r in bought}
    foods=db.query(FoodItem).filter(FoodItem.is_active==True,FoodItem.chef_available==True,FoodItem.stock_qty>0).order_by(FoodItem.is_trending.desc()).limit(20).all()
    ranked=sorted(foods,key=lambda f:(f.id in bought_ids,f.is_trending),reverse=True)[:5]
    return [{"id":f.id,"name":f.name,"category":f.category,"price":float(f.price),"reason":"Based on your previous purchases" if f.id in bought_ids else "Popular and available now"} for f in ranked]

@router.post("/ask")
async def ask_ai(data:AIAskIn,db:Session=Depends(get_db),user:User=Depends(require_roles("admin","chef","staff"))):
    context=business_context(db)
    if not settings.ai_api_key:
        # Transparent local fallback: do not pretend this is a generative model response.
        return {"answer":"AI_PROVIDER is not configured yet. I can still show live operational facts: "+str(context)+". Add AI_API_KEY and AI_MODEL to .env to enable natural-language AI analysis.","provider":"local-analytics-fallback","context":context}
    prompt=("You are the Smart Canteen operations copilot. Use only the supplied data for factual claims. "
            "Give concise, practical suggestions. Do not invent sales, stock, or customer data.\n"
            f"Current operations data: {context}\nUser question: {data.question}")
    url=settings.ai_base_url.rstrip("/")+"/chat/completions"
    async with httpx.AsyncClient(timeout=35) as client:
        response=await client.post(url,headers={"Authorization":f"Bearer {settings.ai_api_key}"},json={"model":settings.ai_model,"messages":[{"role":"system","content":"You are a careful canteen operations assistant."},{"role":"user","content":prompt}],"temperature":0.3})
    if response.status_code>=400: raise HTTPException(502,"AI provider request failed. Check AI_BASE_URL, AI_MODEL and API key.")
    payload=response.json(); answer=payload.get("choices",[{}])[0].get("message",{}).get("content","No response returned")
    return {"answer":answer,"provider":settings.ai_model,"context":context}

@router.get("/forecast")
def demand_forecast(db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    from datetime import datetime, timedelta
    from sqlalchemy import func
    start=datetime.utcnow()-timedelta(days=7)
    rows=db.query(func.date(Order.created_at).label("day"),func.count(Order.id).label("orders")).filter(Order.created_at>=start,Order.status!="cancelled").group_by(func.date(Order.created_at)).all()
    values=[int(r.orders) for r in rows]
    average=round(sum(values)/7,1) if values else 0.0
    # Transparent short-horizon baseline; not presented as a trained ML model.
    if len(values)>=2:
        trend=values[-1]-values[0]
    else: trend=0
    return {"window_days":7,"observed_days":len(values),"daily_orders": [{"date":str(r.day),"orders":int(r.orders)} for r in rows],"next_day_estimate":max(0,round(average+trend*0.25,1)),"confidence":"low" if len(values)<5 else "moderate","method":"7-day average with a small trend adjustment","note":"This is a transparent statistical baseline. Train and validate a time-series model before using forecasts for purchasing or staffing decisions."}
