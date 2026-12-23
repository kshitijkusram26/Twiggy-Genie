"""Diet and allergen rules. Every layer (API, MCP, agent) must use these."""

ALLERGENS = {"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"}
ALIASES = {"milk": "dairy", "wheat": "gluten", "soya": "soy", "nut": "tree_nut"}
DIETS = {"veg": {"veg"}, "jain": {"veg"}, "eggetarian": {"veg", "egg"}, "nonveg": {"veg", "egg", "nonveg"}}


def clean_allergens(values):
    result = set()
    for value in values:
        word = value.strip().lower().replace(" ", "_").removesuffix("s")
        word = ALIASES.get(word, word)
        if word and word not in ALLERGENS:
            raise ValueError(f"unknown allergen: {value}")  # fail closed
        if word:
            result.add(word)
    return result


def is_safe(dish, diet, allergens):
    if dish.veg_type not in DIETS[diet]:
        return False
    if diet == "jain" and not dish.jain_friendly:
        return False
    return not set(dish.allergens) & allergens
