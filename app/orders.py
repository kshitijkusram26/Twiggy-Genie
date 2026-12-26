"""Cart and order rules. REST, MCP and the agent all call these functions."""
import os
import secrets
import time

from sqlalchemy import select, update

from app import services
from app.models import Cart, Confirmation, Dish, Order, Restaurant, User
from app.rules import is_safe

CONFIRM_SECONDS = 600
HIGH_VALUE = 2000
MAX_QUANTITY = 50
STEP = int(os.getenv("STATUS_STEP_SECONDS", "60"))
STATUSES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def check_dish(user, dish, place):
    if not place.is_open:
        raise ValueError("restaurant is closed")
    if place.city.lower() != user.city.lower():
        raise ValueError(f"{place.name} does not deliver to {user.city}")
    if not is_safe(dish, user.diet, set(user.allergens)):
        raise ValueError(f"{dish.name} is blocked by your diet or allergens")


def summarise(db, user_id):
    user = db.get(User, user_id)
    cart = db.get(Cart, user_id)
    if cart is None:
        return {"restaurant_id": None, "items": [], "total": 0}
    place = db.get(Restaurant, cart.restaurant_id)
    items, prep = [], 0
    for dish_id, quantity in cart.items.items():
        dish = db.get(Dish, dish_id)
        check_dish(user, dish, place)  # rechecked: profile may have changed
        prep = max(prep, dish.prep_minutes)
        items.append({"dish_id": dish.id, "name": dish.name, "quantity": quantity,
                      "price": dish.price, "allergens": dish.allergens, "line_total": dish.price * quantity})
    total = sum(i["line_total"] for i in items)
    travel = services.travel_minutes(place.lat, place.lng, *services.city_centre(db, user.city))
    return {"restaurant_id": place.id, "restaurant": place.name, "items": items, "total": total,
            "eta_minutes": prep + travel, "address": user.address or f"{user.city} city centre",
            "over_budget": total > user.budget, "requires_second_confirmation": total > HIGH_VALUE}


def add_to_cart(db, user_id, dish_id, quantity=1, replace_cart=False):
    """Adds quantity to what is already there. A negative quantity removes."""
    cart = db.get(Cart, user_id)
    if cart and replace_cart:
        db.delete(cart)
        db.flush()
        cart = None
    dish = db.get(Dish, dish_id)
    if dish is None:
        raise LookupError("dish not found")
    items = dict(cart.items) if cart else {}
    new_quantity = items.get(dish_id, 0) + quantity
    if new_quantity > MAX_QUANTITY:
        raise ValueError(f"at most {MAX_QUANTITY} of one dish")
    if quantity > 0:
        check_dish(db.get(User, user_id), dish, db.get(Restaurant, dish.restaurant_id))
        if cart and cart.restaurant_id != dish.restaurant_id:
            raise ValueError("cart has another restaurant's items; set replace_cart to start again")
    if new_quantity > 0:
        items[dish_id] = new_quantity
    else:
        items.pop(dish_id, None)
    if cart is None and items:
        db.add(Cart(user_id=user_id, restaurant_id=dish.restaurant_id, items=items))
    elif cart and items:
        cart.items = items
    elif cart:
        db.delete(cart)
    db.flush()
    return summarise(db, user_id)


def preview_order(db, user_id):
    summary = summarise(db, user_id)
    if not summary["items"]:
        raise ValueError("cart is empty")
    confirmation = Confirmation(id=secrets.token_urlsafe(16), user_id=user_id, summary=summary,
                                expires_at=int(time.time()) + CONFIRM_SECONDS)
    db.add(confirmation)
    return {"confirmation_id": confirmation.id, "expires_in_seconds": CONFIRM_SECONDS} | summary


def place_order(db, user_id, confirmation_id, confirm_high_value=False):
    confirmation = db.get(Confirmation, confirmation_id)
    if confirmation is None or confirmation.user_id != user_id:
        raise ValueError("invalid confirmation id; call preview_order")
    if confirmation.used or confirmation.expires_at < time.time():
        raise ValueError("confirmation id is used or expired; call preview_order")
    if summarise(db, user_id) != confirmation.summary:
        raise ValueError("cart changed since the preview; call preview_order")
    if confirmation.summary["total"] > HIGH_VALUE and not confirm_high_value:
        raise ValueError(f"total is above Rs {HIGH_VALUE}; ask the user again, then set confirm_high_value")
    # conditional update, so two parallel calls cannot both use the same id
    claimed = db.execute(update(Confirmation)
                         .where(Confirmation.id == confirmation_id, Confirmation.used.is_(False))
                         .values(used=True))
    if claimed.rowcount != 1:
        raise ValueError("confirmation id already used")
    order = Order(user_id=user_id, summary=confirmation.summary, created_at=int(time.time()))
    db.add(order)
    db.delete(db.get(Cart, user_id))
    db.flush()
    return order_view(order)


def order_view(order):
    """Status simulator: status is worked out from the time since the order."""
    step = min(int(time.time() - order.created_at) // STEP, len(STATUSES) - 1)
    status = "CANCELLED" if order.cancelled else STATUSES[step]
    return {"order_id": order.id, "status": status} | order.summary


def get_order(db, user_id, order_id):
    order = db.get(Order, order_id)
    if order is None or order.user_id != user_id:
        raise LookupError("order not found")
    return order


def track_order(db, user_id, order_id):
    return order_view(get_order(db, user_id, order_id))


def cancel_order(db, user_id, order_id):
    order = get_order(db, user_id, order_id)
    if order_view(order)["status"] not in ("PLACED", "ACCEPTED"):
        raise ValueError("order can no longer be cancelled")
    order.cancelled = True
    return order_view(order)


def recent_orders(db, user_id):
    query = select(Order).where(Order.user_id == user_id).order_by(Order.id.desc()).limit(5)
    return [order_view(order) for order in db.scalars(query)]
