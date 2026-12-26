from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app import orders
from app.auth import current_user_id
from app.db import SessionLocal

router = APIRouter(prefix="/api")


class CartChange(BaseModel):
    dish_id: str
    quantity: int = Field(1, ge=-50, le=50)
    replace_cart: bool = False


class PlaceOrder(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False


def run(function, *args):
    with SessionLocal.begin() as db:
        return function(db, *args)


@router.get("/cart")
def view_cart(user_id: int = Depends(current_user_id)):
    return run(orders.summarise, user_id)


@router.post("/cart")
def add_to_cart(body: CartChange, user_id: int = Depends(current_user_id)):
    return run(orders.add_to_cart, user_id, body.dish_id, body.quantity, body.replace_cart)


@router.post("/orders/preview")
def preview_order(user_id: int = Depends(current_user_id)):
    return run(orders.preview_order, user_id)


@router.post("/orders")
def place_order(body: PlaceOrder, user_id: int = Depends(current_user_id)):
    return run(orders.place_order, user_id, body.confirmation_id, body.confirm_high_value)


@router.get("/orders")
def list_orders(user_id: int = Depends(current_user_id)):
    return run(orders.recent_orders, user_id)


@router.get("/orders/{order_id}")
def track_order(order_id: int, user_id: int = Depends(current_user_id)):
    return run(orders.track_order, user_id, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: int, user_id: int = Depends(current_user_id)):
    return run(orders.cancel_order, user_id, order_id)
