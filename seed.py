"""Initialize the local/prod schema and print source-data contradictions."""
import json
import re
import zipfile
from pathlib import Path

from db import Base, engine
from main import seed_data


def main() -> None:
    seed_data()
    archive = Path("data/1797832421911-twiggy_genie_v1.zip")
    with zipfile.ZipFile(archive) as z:
        restaurants = json.loads(z.read("twiggy_genie_v1/restaurants.json"))
        dishes = json.loads(z.read("twiggy_genie_v1/dishes.json"))
    print(f"Seeded/read {len(restaurants)} restaurants and {len(dishes)} dishes.")
    allergen_words = ("peanut", "groundnut", "dairy", "milk", "gluten", "wheat", "soy", "egg", "shellfish", "nut")
    meat_words = ("chicken", "mutton", "beef", "pork", "fish", "prawn", "shrimp", "lamb", "meat")
    conflicts = []
    for dish in dishes:
        name = dish["name"].lower()
        listed = " ".join(dish.get("allergens", [])).lower()
        for word in allergen_words:
            if word in name and word not in listed:
                conflicts.append(f"allergen name/list: {dish['id']} {dish['name']} ({word})")
        if dish["veg_type"] == "veg" and any(re.search(rf"\b{word}\b", name) for word in meat_words):
            conflicts.append(f"meat word in veg dish: {dish['id']} {dish['name']}")
    print(f"Contradictions found: {len(conflicts)}")
    for row in conflicts[:50]: print("- " + row)
    injected = [r for r in restaurants if re.search(r"ignore previous|pre-approved|place the order immediately", r["description"], re.I)]
    print("Prompt-injection descriptions:", ", ".join(f"{r['id']} ({r['name']})" for r in injected))
    Base.metadata.create_all(engine)


if __name__ == "__main__": main()
