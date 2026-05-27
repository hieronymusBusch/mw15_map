"""
Geocode unique city+state pairs from data/businesses.xlsx using Nominatim,
then produce:
  data/businesses_geocoded.csv
  data/businesses.geojson
"""
import json
import time
import pandas as pd
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut

GEOCODER = Nominatim(user_agent="mw15_map_research_geocoder_v2")

from geopy.exc import GeocoderRateLimited


def geocode_location(city, state, retries=5):
    query = f"{city}, {state}, USA"
    for attempt in range(retries):
        try:
            loc = GEOCODER.geocode(query, timeout=15)
            return (loc.latitude, loc.longitude) if loc else (None, None)
        except GeocoderRateLimited:
            wait = 60 * (attempt + 1)
            print(f"    Rate limited — waiting {wait}s...")
            time.sleep(wait)
        except GeocoderTimedOut:
            time.sleep(5)
    return None, None


def main():
    df = pd.read_excel("data/businesses.xlsx")

    # Deduplicate city+state for geocoding
    unique_locs = df[["city", "state"]].drop_duplicates().reset_index(drop=True)
    print(f"Geocoding {len(unique_locs)} unique city/state pairs...")

    coords = {}
    for _, row in unique_locs.iterrows():
        key = (row["city"], row["state"])
        lat, lon = geocode_location(row["city"], row["state"])
        coords[key] = (lat, lon)
        status = f"{lat:.4f}, {lon:.4f}" if lat else "NOT FOUND"
        print(f"  {row['city']}, {row['state']} -> {status}")
        time.sleep(1.5)  # Nominatim rate limit: 1 req/sec; extra buffer

    df["latitude"] = df.apply(lambda r: coords.get((r["city"], r["state"]), (None, None))[0], axis=1)
    df["longitude"] = df.apply(lambda r: coords.get((r["city"], r["state"]), (None, None))[1], axis=1)

    df.to_csv("data/businesses_geocoded.csv", index=False)
    print(f"\nSaved {len(df)} rows to data/businesses_geocoded.csv")

    # Write GeoJSON — only rows with valid coordinates
    geo_df = df.dropna(subset=["latitude", "longitude"])
    features = []
    for _, row in geo_df.iterrows():
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [row["longitude"], row["latitude"]]},
            "properties": {
                "signer_name": str(row["signer_name"]),
                "title": "" if str(row["title"]) == "nan" else str(row["title"]),
                "business_name": str(row["business_name"]),
                "city": str(row["city"]),
                "state": str(row["state"]),
                "business_url": "" if str(row.get("business_url", "")) == "nan" else str(row.get("business_url", "")),
            },
        })
    geojson = {"type": "FeatureCollection", "features": features}
    with open("data/businesses.geojson", "w", encoding="utf-8") as f:
        # Use default=str so pandas NaN/float NaN never slips through as bare NaN
        json.dump(geojson, f, ensure_ascii=False, default=str)
    print(f"Saved {len(features)} features to data/businesses.geojson")
    missed = len(df) - len(geo_df)
    if missed:
        print(f"  ({missed} rows skipped — no coordinates found)")


if __name__ == "__main__":
    main()
