import requests

PLACES_API = "https://maps.googleapis.com/maps/api/place"

AMENITY_KEYWORDS = {
    "refrigerator_dispenser": [
        "water dispenser", "ice dispenser", "ice maker", "dispenser fridge",
        "french door refrigerator", "side-by-side", "external dispenser", "in-door ice",
        "water and ice", "ice and water",
    ],
    "coffee_machine": [
        "coffee machine", "coffee maker", "coffee bar", "coffee station",
        "espresso", "keurig", "clubhouse coffee", "complimentary coffee",
        "coffee in the", "free coffee",
    ],
    "balcony": [
        "balcony", "patio", "terrace", "private outdoor", "balconi",
        "outdoor space", "private deck",
    ],
    "gym": [
        "gym", "fitness center", "fitness room", "workout room", "exercise room",
        "weight room", "fitness facility", "cardio", "treadmill",
    ],
    "pool": [
        "pool", "swimming pool", "resort-style pool", "rooftop pool",
        "lap pool", "heated pool", "resort pool",
    ],
    "free_parking": [
        "free parking", "complimentary parking", "no parking fee",
        "covered parking free", "free covered", "free garage",
        "parking included", "parking is free", "free assigned",
    ],
    "high_floor": [
        "top floor", "high floor", "upper floor", "penthouse", "upper level",
        "highest floor", "upper unit", "city view", "skyline view",
        "floor view", "high rise",
    ],
}

AMENITY_LABELS = {
    "refrigerator_dispenser": "Fridge w/ Dispenser",
    "coffee_machine": "Coffee Machine (Common Area)",
    "balcony": "Balcony / Patio",
    "gym": "Gym / Fitness Center",
    "pool": "Pool",
    "free_parking": "Free Parking",
    "high_floor": "High Floor Units",
}


def search_apartments(location: str, api_key: str) -> list[dict]:
    seen: set[str] = set()
    results: list[dict] = []

    queries = [
        f"luxury apartment complex {location}",
        f"apartments for rent {location}",
        f"apartment homes {location}",
    ]

    for query in queries:
        params = {"query": query, "key": api_key}
        try:
            resp = requests.get(f"{PLACES_API}/textsearch/json", params=params, timeout=15)
            resp.raise_for_status()
            for r in resp.json().get("results", []):
                if r["place_id"] not in seen:
                    results.append(r)
                    seen.add(r["place_id"])
        except requests.RequestException:
            continue

    return results


def get_place_details(place_id: str, api_key: str) -> dict:
    params = {
        "place_id": place_id,
        "fields": (
            "name,formatted_address,rating,user_ratings_total,"
            "reviews,website,formatted_phone_number,url"
        ),
        "key": api_key,
    }
    resp = requests.get(f"{PLACES_API}/details/json", params=params, timeout=15)
    resp.raise_for_status()
    return resp.json().get("result", {})


def score_amenities(reviews: list[dict], required: list[str]) -> dict[str, bool]:
    combined = " ".join(r.get("text", "") for r in reviews).lower()
    return {
        amenity: any(kw in combined for kw in AMENITY_KEYWORDS.get(amenity, []))
        for amenity in required
    }


def amenity_match_pct(scores: dict[str, bool]) -> int:
    if not scores:
        return 0
    matched = sum(1 for v in scores.values() if v)
    return round(matched / len(scores) * 100)
