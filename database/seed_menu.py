from backend.database import SessionLocal, Base, engine
from backend import models
from backend.models import FoodItem, Ingredient

SAMPLE_FOODS = [
    ("Paneer Biryani","Lunch","Aromatic basmati rice with paneer and spices",160,"🍛","General",35,True),
    ("Masala Dosa","South Indian","Crispy dosa with potato masala and chutneys",90,"🥞","South Indian",25,True),
    ("Veg Burger","Fast Food","Vegetable patty, lettuce and house sauce",110,"🍔","Fast Food",20,True),
    ("Cold Coffee","Beverages","Chilled coffee with milk",75,"🥤","General",10,False),
    ("Hakka Noodles","Chinese","Wok-tossed noodles with fresh vegetables",130,"🍜","Chinese",20,True),
    ("Gulab Jamun","Desserts","Warm milk-solid dumplings in syrup",55,"🍮","General",8,False),
    ("Idli Sambar","South Indian","Steamed idli served with sambar",70,"🥣","South Indian",15,False),
    ("Fresh Lime Soda","Beverages","Fresh lime with soda and mint",50,"🍋","General",5,False),
]

def main():
    Base.metadata.create_all(bind=engine); db=SessionLocal()
    try:
        for name,category,description,price,emoji,specialty,prep,trending in SAMPLE_FOODS:
            if not db.query(FoodItem).filter(FoodItem.name==name).first():
                db.add(FoodItem(name=name,category=category,description=description,price=price,image_url="",chef_specialization=specialty,stock_qty=100,is_active=True,chef_available=True,is_trending=trending,prep_minutes=prep))
        for name,unit,qty,reorder,cost in [("Rice","kg",40,10,65),("Paneer","kg",8,3,320),("Cooking oil","litre",15,5,140),("Potato","kg",20,6,35),("Wheat flour","kg",20,5,38),("Milk","litre",25,8,58)]:
            if not db.query(Ingredient).filter(Ingredient.name==name).first(): db.add(Ingredient(name=name,unit=unit,stock_qty=qty,reorder_level=reorder,unit_cost=cost))
        db.commit(); print("Sample menu and inventory created. No demo users were created.")
    finally: db.close()
if __name__=="__main__": main()
