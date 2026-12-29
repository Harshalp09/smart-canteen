from backend.models import FoodItem, ChefProfile

def refresh_food_availability(db):
    profiles=db.query(ChefProfile).all()
    available={p.specialization.strip().lower() for p in profiles if p.attendance_status=="available" and not p.is_on_break}
    for food in db.query(FoodItem).all():
        spec=(food.chef_specialization or "General").strip().lower()
        food.chef_available = spec in ("general","all") or spec in available
    db.commit()
