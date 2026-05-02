import anthropic


ANALYSIS_PROMPT = """\
You are analyzing Google reviews for an apartment complex to help a prospective resident.

Apartment: {name}
Location: {address}
Google Rating: {rating}/5 ({total} reviews)

REVIEWS:
{reviews_text}

Analyze these reviews and respond in EXACTLY this format (keep each section header verbatim):

ISSUES:
- [list each distinct problem or complaint — maintenance, noise, pests, management, parking, etc.]
- [one issue per bullet]

POSITIVES:
- [list each positive aspect residents mention]
- [one positive per bullet]

COMMUNITY VIBE:
[2-3 sentences: what residents say about neighbors, community events, safety, and the overall living experience]

MANAGEMENT:
[1-2 sentences: how responsive and professional is management/staff according to residents]

AMENITY NOTES:
[1-2 sentences: what residents specifically say about the gym, pool, common areas, parking, and appliances]

OVERALL VERDICT:
[One sentence honest summary of whether this is a good place to live based on reviews]
"""


def analyze_reviews(
    name: str,
    address: str,
    rating: float,
    total_ratings: int,
    reviews: list[dict],
    client: anthropic.Anthropic,
) -> dict:
    if not reviews:
        empty = {"issues": [], "positives": [], "community": "No reviews available.",
                 "management": "No reviews available.", "amenity_notes": "No reviews available.",
                 "verdict": "Insufficient review data.", "raw": ""}
        return empty

    reviews_text = "\n\n".join(
        f"★{'★' * int(r.get('rating', 0))}{'☆' * (5 - int(r.get('rating', 0)))} "
        f"({r.get('relative_time_description', '')}) — {r.get('author_name', 'Anonymous')}\n"
        f"{r.get('text', '').strip()}"
        for r in reviews
    )

    prompt = ANALYSIS_PROMPT.format(
        name=name,
        address=address,
        rating=rating,
        total=total_ratings,
        reviews_text=reviews_text,
    )

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1200,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text
    return _parse_analysis(raw)


def _parse_analysis(text: str) -> dict:
    result: dict = {
        "issues": [], "positives": [], "community": "",
        "management": "", "amenity_notes": "", "verdict": "", "raw": text,
    }

    section_map = {
        "ISSUES:": "issues",
        "POSITIVES:": "positives",
        "COMMUNITY VIBE:": "community",
        "MANAGEMENT:": "management",
        "AMENITY NOTES:": "amenity_notes",
        "OVERALL VERDICT:": "verdict",
    }

    current = None
    for line in text.splitlines():
        stripped = line.strip()
        matched = False
        for header, key in section_map.items():
            if stripped.upper().startswith(header):
                current = key
                matched = True
                break
        if matched:
            continue
        if current and stripped:
            if current in ("issues", "positives"):
                cleaned = stripped.lstrip("-•* ").strip()
                if cleaned:
                    result[current].append(cleaned)
            else:
                sep = " " if result[current] else ""
                result[current] += sep + stripped

    return result
