from app.routers import products
from app.routers import inventory
from backend import app

app.include_router(products.router)
app.include_router(inventory.router)