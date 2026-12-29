# Project scope and implementation status

| Requirement | Implementation in this package |
|---|---|
| HTML/CSS/Vanilla JS frontend | Implemented |
| Python FastAPI backend | Implemented |
| MySQL Workbench schema | `database/schema.sql` |
| Admin/customer/chef/service roles | Server-side role guards and separate role views |
| Secure real login | Password hashing, JWT access tokens, HttpOnly refresh cookie |
| Customer registration | Implemented; always creates customer |
| Admin staff provisioning | Implemented in admin dashboard |
| Password reset | One-time token flow; SMTP optional |
| Login throttling | In-process local throttle; Redis recommended for production |
| Menu CRUD | Admin create/update/hide/publish |
| Customer cart/checkout | Implemented; quote recalculated server-side |
| Loyalty / bestseller / repeat-purchase offers | Implemented |
| Order lifecycle | Pending → preparing → ready → completed; role-gated transitions |
| Chef attendance and specialty availability | Implemented |
| Live order updates | Authenticated WebSocket; single-process local implementation |
| Food stock and ingredient inventory | Implemented; recipe mapping API controls ingredient deduction |
| QR table ordering | QR generation endpoint and table-code order field |
| Razorpay | Optional create/verify checkout integration; production webhook reconciliation still required |
| AI copilot | Real OpenAI-compatible chat API when configured; explicit local fallback otherwise |
| Recommendations | Data-driven customer purchase/trending recommendations |
| Sales export | Admin CSV export |
| ML demand forecast | Not claimed as trained ML; requires historical data and model training |
| Multi-worker WebSocket fan-out | Redis/pub-sub is a production enhancement |
