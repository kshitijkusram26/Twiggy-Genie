from math import asin, ceil, cos, radians, sin, sqrt

from sqlalchemy import func, or_, select

from app.models import Dish, Restaurant
from app.rules import DIETS, clean_allergens, is_safe

SPEED_KMPH = 20


def city_centre(db, city):
    lat, lng = db.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng))
        .where(func.lower(Restaurant.city) == city.lower())
    ).one()
    if lat is None:
        raise ValueError(f"we do not deliver in {city}")
    return lat, lng


def travel_minutes(lat1, lng1, lat2, lng2):
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    km = 2 * 6371 * asin(sqrt(a))
    return ceil(km / SPEED_KMPH * 60)


def dish_view(dish):
    fields = ("id", "name", "veg_type", "jain_friendly", "spice_level", "allergens", "price", "prep_minutes", "rating")
    return {f: getattr(dish, f) for f in fields}


def search(db, city, diet="nonveg", allergens=(), q=None, cuisine=None, max_price=None,
           min_rating=None, min_spice=None, max_eta=None, lat=None, lng=None, limit=20):
    if diet not in DIETS:
        raise ValueError(f"unknown diet: {diet}")
    blocked = clean_allergens(allergens)
    if lat is None or lng is None:
        lat, lng = city_centre(db, city)

    query = (select(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id)
             .where(func.lower(Restaurant.city) == city.lower(), Restaurant.is_open))
    if q:
        query = query.where(or_(Dish.name.icontains(q, autoescape=True),
                                Restaurant.name.icontains(q, autoescape=True)))
    if cuisine:
        query = query.where(func.lower(Restaurant.cuisine) == cuisine.lower())
    if max_price is not None:
        query = query.where(Dish.price <= max_price)
    if min_rating is not None:
        query = query.where(Restaurant.rating >= min_rating)
    if min_spice is not None:
        query = query.where(Dish.spice_level >= min_spice)

    results = []
    for dish, place in db.execute(query):
        eta = dish.prep_minutes + travel_minutes(place.lat, place.lng, lat, lng)
        if not is_safe(dish, diet, blocked) or (max_eta is not None and eta > max_eta):
            continue
        # restaurant description is left out on purpose: it is untrusted text
        results.append(dish_view(dish) | {"restaurant_id": place.id, "restaurant": place.name,
                                          "cuisine": place.cuisine, "eta_minutes": eta})
    results.sort(key=lambda r: (-r["rating"], r["eta_minutes"], r["price"]))
    return results[:limit]


def menu(db, restaurant_id, diet="nonveg", allergens=()):
    if diet not in DIETS:
        raise ValueError(f"unknown diet: {diet}")
    place = db.get(Restaurant, restaurant_id)
    if place is None:
        raise LookupError("restaurant not found")
    blocked = clean_allergens(allergens)
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id))
    return {"id": place.id, "name": place.name, "city": place.city, "cuisine": place.cuisine,
            "rating": place.rating, "is_open": place.is_open,
            "dishes": [dish_view(d) for d in dishes if is_safe(d, diet, blocked)]}
