from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import Feedback,Order,User
from backend.schemas import FeedbackIn
from backend.security import require_roles
router=APIRouter(prefix="/api/feedback",tags=["Feedback"])
@router.post("",status_code=201)
def add_feedback(data:FeedbackIn,db:Session=Depends(get_db),user:User=Depends(require_roles("customer"))):
    if data.order_id:
        order=db.get(Order,data.order_id)
        if not order or order.customer_id!=user.id or order.status!="completed": raise HTTPException(403,"Feedback is available only for your completed orders")
    item=Feedback(customer_id=user.id,food_id=data.food_id,order_id=data.order_id,rating=data.rating,comment=data.comment)
    db.add(item); db.commit(); return {"message":"Thank you for your feedback"}
@router.get("/summary")
def feedback_summary(db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    rows=db.query(Feedback).order_by(Feedback.created_at.desc()).limit(200).all()
    return [{"id":r.id,"customer_id":r.customer_id,"food_id":r.food_id,"rating":r.rating,"comment":r.comment,"created_at":r.created_at.isoformat()} for r in rows]
