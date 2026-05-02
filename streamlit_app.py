import os
import streamlit as st
import anthropic
from src.apartment_search import (
    search_apartments, get_place_details, score_amenities,
    amenity_match_pct, AMENITY_LABELS,
)
from src.review_analyzer import analyze_reviews

st.set_page_config(
    page_title="Apartment Finder",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🏠 Smart Apartment Finder")
st.caption(
    "Search apartments by amenity, then dig into real resident reviews "
    "— issues, community vibe, and management quality all surfaced by AI."
)

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("🔑 API Keys")
    google_key = st.text_input(
        "Google Places API Key",
        type="password",
        value=os.getenv("GOOGLE_PLACES_API_KEY", ""),
        help="Required — enables apartment search and review retrieval.",
    )
    anthropic_key = st.text_input(
        "Anthropic API Key",
        type="password",
        value=os.getenv("ANTHROPIC_API_KEY", ""),
        help="Required — powers AI review analysis.",
    )

    st.divider()

    st.header("📍 Location")
    location = st.text_input("City / Area", value="Plano, TX")

    st.divider()

    st.header("✅ Required Amenities")
    st.caption("Only apartments mentioning these in reviews will be scored higher.")
    amenity_selections = {
        "refrigerator_dispenser": st.checkbox("Refrigerator w/ External Dispenser", value=True),
        "coffee_machine":         st.checkbox("Coffee Machine (Common Area)",         value=True),
        "high_floor":             st.checkbox("Highest Floor / High-Rise Units",      value=True),
        "balcony":                st.checkbox("Balcony / Patio",                      value=True),
        "gym":                    st.checkbox("Gym / Fitness Center",                 value=True),
        "pool":                   st.checkbox("Pool",                                  value=True),
        "free_parking":           st.checkbox("Free Parking",                         value=True),
    }
    required_amenities = [k for k, v in amenity_selections.items() if v]

    st.divider()
    st.header("⚙️ Options")
    min_rating = st.slider("Minimum Google Rating", 1.0, 5.0, 3.5, 0.5)
    max_results = st.slider("Max Apartments to Analyze", 5, 20, 10)

    search_clicked = st.button("🔍 Search Apartments", type="primary", use_container_width=True)

# ── Main ──────────────────────────────────────────────────────────────────────
if not search_clicked:
    st.info(
        "👈  Enter your API keys and location in the sidebar, select your required amenities, "
        "then click **Search Apartments**."
    )
    with st.expander("ℹ️ How it works"):
        st.markdown(
            """
            1. **Discovers** apartment complexes in your target area via Google Places.
            2. **Retrieves** up to 5 Google reviews per complex.
            3. **Scores** each complex by how many of your required amenities are mentioned in reviews.
            4. **Analyzes** every review set with Claude — surfacing issues, positives, community notes, and management quality.
            5. **Ranks** results so the best match appears first.

            > **Note:** Amenity detection is based on what residents *mention* in reviews.
            > A complex may have an amenity without it appearing in the 5 reviews Google returns.
            > Always verify directly with the leasing office.
            """
        )
    st.stop()

if not google_key:
    st.error("Google Places API Key is required. Add it in the sidebar.")
    st.stop()

if not anthropic_key:
    st.error("Anthropic API Key is required. Add it in the sidebar.")
    st.stop()

claude = anthropic.Anthropic(api_key=anthropic_key)

# ── Search ────────────────────────────────────────────────────────────────────
with st.spinner(f"Searching for apartments in **{location}**…"):
    try:
        raw_results = search_apartments(location, google_key)
    except Exception as e:
        st.error(f"Google Places search failed: {e}")
        st.stop()

if not raw_results:
    st.warning("No apartments found. Try a different location or check your API key.")
    st.stop()

# Filter by rating
filtered = [r for r in raw_results if r.get("rating", 0) >= min_rating]
if not filtered:
    st.warning(f"No apartments found with a rating ≥ {min_rating}. Lower the minimum rating in the sidebar.")
    st.stop()

# Cap at max_results
to_analyze = filtered[:max_results]

st.success(
    f"Found **{len(raw_results)}** apartments, **{len(filtered)}** rated ≥ {min_rating} — "
    f"analyzing top **{len(to_analyze)}**."
)

# ── Detail + Analysis ─────────────────────────────────────────────────────────
progress = st.progress(0, text="Fetching details and analyzing reviews…")
apartments: list[dict] = []

for i, place in enumerate(to_analyze):
    progress.progress((i + 1) / len(to_analyze), text=f"Analyzing: {place.get('name', '…')}")
    try:
        details = get_place_details(place["place_id"], google_key)
    except Exception:
        continue

    reviews = details.get("reviews", [])
    amenity_scores = score_amenities(reviews, required_amenities)
    match_pct = amenity_match_pct(amenity_scores)

    analysis = analyze_reviews(
        name=details.get("name", place.get("name", "Unknown")),
        address=details.get("formatted_address", ""),
        rating=details.get("rating", place.get("rating", 0)),
        total_ratings=details.get("user_ratings_total", place.get("user_ratings_total", 0)),
        reviews=reviews,
        client=claude,
    )

    apartments.append({
        "name":          details.get("name", place.get("name", "Unknown")),
        "address":       details.get("formatted_address", ""),
        "rating":        details.get("rating", place.get("rating", 0)),
        "total_ratings": details.get("user_ratings_total", place.get("user_ratings_total", 0)),
        "maps_url":      details.get("url", ""),
        "website":       details.get("website", ""),
        "phone":         details.get("formatted_phone_number", ""),
        "reviews":       reviews,
        "amenity_scores": amenity_scores,
        "match_pct":     match_pct,
        "analysis":      analysis,
    })

progress.empty()

# Sort by amenity match % then by Google rating
apartments.sort(key=lambda x: (x["match_pct"], x["rating"]), reverse=True)

# ── Results ────────────────────────────────────────────────────────────────────
st.divider()
st.subheader(f"🏆 Results — {len(apartments)} Apartments Analyzed")

for apt in apartments:
    rating_stars = "⭐" * round(apt["rating"])
    match_color = "green" if apt["match_pct"] >= 70 else ("orange" if apt["match_pct"] >= 40 else "red")
    header = (
        f"**{apt['name']}** &nbsp;|&nbsp; "
        f"{rating_stars} {apt['rating']}/5 ({apt['total_ratings']:,} reviews) &nbsp;|&nbsp; "
        f":{match_color}[Amenity match: {apt['match_pct']}%]"
    )

    with st.expander(header, expanded=(apartments.index(apt) == 0)):
        col_left, col_right = st.columns([3, 2])

        with col_left:
            if apt["address"]:
                st.markdown(f"📍 {apt['address']}")
            if apt["phone"]:
                st.markdown(f"📞 {apt['phone']}")
            links = []
            if apt["maps_url"]:
                links.append(f"[Google Maps]({apt['maps_url']})")
            if apt["website"]:
                links.append(f"[Website]({apt['website']})")
            if links:
                st.markdown("🔗 " + " · ".join(links))

        with col_right:
            st.markdown("**Amenity Detection** _(from reviews)_")
            if required_amenities:
                for amenity, found in apt["amenity_scores"].items():
                    label = AMENITY_LABELS.get(amenity, amenity)
                    icon = "✅" if found else "❓"
                    st.markdown(f"{icon} {label}")
            else:
                st.caption("No amenities selected.")

        st.divider()

        analysis = apt["analysis"]
        tab_issues, tab_pos, tab_community, tab_mgmt, tab_amenities, tab_raw = st.tabs([
            "🚨 Issues",
            "✨ Positives",
            "🏘️ Community Vibe",
            "👔 Management",
            "🛁 Amenity Notes",
            "📝 Raw Reviews",
        ])

        with tab_issues:
            verdict = analysis.get("verdict", "")
            if verdict:
                st.info(f"**Verdict:** {verdict}")
            issues = analysis.get("issues", [])
            if issues:
                for issue in issues:
                    st.markdown(f"- 🔴 {issue}")
            else:
                st.success("No significant issues found in reviews.")

        with tab_pos:
            positives = analysis.get("positives", [])
            if positives:
                for pos in positives:
                    st.markdown(f"- 🟢 {pos}")
            else:
                st.caption("No positives explicitly mentioned.")

        with tab_community:
            community = analysis.get("community", "")
            if community:
                st.markdown(community)
            else:
                st.caption("No community feedback found.")

        with tab_mgmt:
            mgmt = analysis.get("management", "")
            if mgmt:
                st.markdown(mgmt)
            else:
                st.caption("No management feedback found.")

        with tab_amenities:
            amenity_notes = analysis.get("amenity_notes", "")
            if amenity_notes:
                st.markdown(amenity_notes)
            else:
                st.caption("No amenity-specific feedback found in reviews.")

        with tab_raw:
            reviews = apt["reviews"]
            if reviews:
                for r in reviews:
                    stars = "⭐" * int(r.get("rating", 0))
                    st.markdown(
                        f"**{r.get('author_name', 'Anonymous')}** — {stars} "
                        f"_{r.get('relative_time_description', '')}_"
                    )
                    st.markdown(r.get("text", "_No text_"))
                    st.divider()
            else:
                st.caption("No reviews retrieved.")

# ── Footer ────────────────────────────────────────────────────────────────────
st.divider()
st.caption(
    "Data sourced from Google Places API. Reviews limited to 5 per property. "
    "Amenity detection is keyword-based from review text — always verify with the leasing office. "
    "Review analysis powered by Claude (Anthropic)."
)
