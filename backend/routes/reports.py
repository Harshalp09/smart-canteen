import csv, io
from fastapi import APIRouter,Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import Order
from backend.security import require_roles
from backend.models import User
router=APIRouter(prefix="/api/reports",tags=["Reports"])
@router.get("/orders.csv")
def export_orders(db:Session=Depends(get_db),user:User=Depends(require_roles("admin"))):
    out=io.StringIO(); writer=csv.writer(out); writer.writerow(["Order","Customer ID","Status","Subtotal","Discount","Total","Payment status","Created at"])
    for o in db.query(Order).order_by(Order.created_at.desc()).all(): writer.writerow([o.token,o.customer_id,o.status,o.subtotal,o.discount,o.total,o.payment_status,o.created_at.isoformat()])
    out.seek(0)
    return StreamingResponse(iter([out.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=smart-canteen-orders.csv"})
