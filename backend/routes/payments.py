import hmac, hashlib
import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.config import settings
from backend.database import get_db
from backend.models import Order, Payment, User
from backend.security import require_roles, current_user
from pydantic import BaseModel, Field
router=APIRouter(prefix="/api/payments",tags=["Payments"])

@router.get("/config")
def payment_config():
    return {"razorpay_enabled":bool(settings.razorpay_key_id and settings.razorpay_key_secret),"razorpay_key_id":settings.razorpay_key_id or None}
class VerifyPaymentIn(BaseModel):
    order_id:int
    razorpay_order_id:str
    razorpay_payment_id:str
    razorpay_signature:str

@router.post("/razorpay/create/{order_id}")
async def create_razorpay_order(order_id:int,db:Session=Depends(get_db),user:User=Depends(require_roles("customer"))):
    if not settings.razorpay_key_id or not settings.razorpay_key_secret: raise HTTPException(503,"Razorpay is not configured. Add RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to .env")
    order=db.get(Order,order_id)
    if not order or order.customer_id!=user.id: raise HTTPException(404,"Order not found")
    if order.payment_status=="paid": raise HTTPException(409,"Order is already paid")
    async with httpx.AsyncClient(timeout=25) as client:
        r=await client.post("https://api.razorpay.com/v1/orders",auth=(settings.razorpay_key_id,settings.razorpay_key_secret),json={"amount":int(round(float(order.total)*100)),"currency":"INR","receipt":order.token,"notes":{"internal_order_id":str(order.id)}})
    if r.status_code>=400: raise HTTPException(502,"Razorpay order creation failed")
    data=r.json(); payment=Payment(order_id=order.id,provider_order_id=data["id"],amount=order.total,method="razorpay",status="created")
    db.add(payment); db.commit()
    return {"key_id":settings.razorpay_key_id,"razorpay_order_id":data["id"],"amount":data["amount"],"currency":data["currency"],"order_token":order.token}

@router.post("/razorpay/verify")
def verify_razorpay(data:VerifyPaymentIn,db:Session=Depends(get_db),user:User=Depends(require_roles("customer"))):
    if not settings.razorpay_key_secret: raise HTTPException(503,"Razorpay is not configured")
    order=db.get(Order,data.order_id)
    if not order or order.customer_id!=user.id: raise HTTPException(404,"Order not found")
    expected=hmac.new(settings.razorpay_key_secret.encode(),f"{data.razorpay_order_id}|{data.razorpay_payment_id}".encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,data.razorpay_signature): raise HTTPException(400,"Payment signature verification failed")
    payment=db.query(Payment).filter(Payment.order_id==order.id,Payment.provider_order_id==data.razorpay_order_id).first()
    if not payment: raise HTTPException(404,"Payment attempt not found")
    payment.provider_payment_id=data.razorpay_payment_id; payment.status="paid"; order.payment_status="paid"; db.commit()
    return {"message":"Payment verified successfully","order_id":order.id,"payment_status":"paid"}
