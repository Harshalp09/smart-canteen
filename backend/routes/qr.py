from io import BytesIO
import re
import qrcode
from fastapi import APIRouter,HTTPException
from fastapi.responses import StreamingResponse
from backend.config import settings
router=APIRouter(prefix="/api/qr",tags=["QR Ordering"])
@router.get("/table/{table_code}")
def table_qr(table_code:str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,24}",table_code): raise HTTPException(400,"Invalid table code")
    target=f"{settings.frontend_url}/?table={table_code}"
    image=qrcode.make(target); output=BytesIO(); image.save(output,format="PNG"); output.seek(0)
    return StreamingResponse(output,media_type="image/png",headers={"Content-Disposition":f'inline; filename="table-{table_code}.png"'})
