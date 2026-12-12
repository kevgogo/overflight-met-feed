import csv
import json
import random
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

API = "https://collectionapi.metmuseum.org/public/collection/v1"
CSV_PATH = "MetObjects-full.csv"
OUTPUT_PATH = "feed.json"
MAX_WALLPAPERS_COUNT = 1000  # hard cap in Overflight's WallpaperProviderService.kt


def http_get_json(url, retries=3, timeout=15):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "overflight-feed-builder/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            if attempt == retries - 1:
                print(f"  ! failed {url}: {e}")
                return None
            time.sleep(1.0)


def load_candidates():
    rows = []
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("Is Highlight") == "True" and row.get("Is Public Domain") == "True":
                rows.append(row)
    return rows


def build_entry(csv_row, api_obj):
    image = api_obj.get("primaryImage") or api_obj.get("primaryImageSmall")
    if not image:
        return None
    tags = []
    for field in ("Department", "Culture", "Medium"):
        val = csv_row.get(field)
        if val:
            tags.append(str(val)[:40])
    return {
        "location": csv_row.get("Department") or "The Met",
        "title": csv_row.get("Title") or api_obj.get("title") or "Untitled",
        "author": csv_row.get("Artist Display Name") or csv_row.get("Culture") or "Unknown",
        "tags": tags[:5],
        "url_img": image,
    }


def main():
    print("Loading candidates from CSV...")
    candidates = load_candidates()
    print(f"Candidates (Is Highlight=True, Is Public Domain=True): {len(candidates)}")
    random.shuffle(candidates)

    entries = []
    seen_images = set()
    for i, row in enumerate(candidates):
        if len(entries) >= MAX_WALLPAPERS_COUNT:
            break
        obj_id = row.get("Object ID")
        if not obj_id:
            continue
        data = http_get_json(f"{API}/objects/{obj_id}")
        if not data:
            continue
        entry = build_entry(row, data)
        if entry and entry["url_img"] not in seen_images:
            seen_images.add(entry["url_img"])
            entries.append(entry)
            if len(entries) % 25 == 0:
                print(f"  [{len(entries)}/{min(MAX_WALLPAPERS_COUNT, len(candidates))}] {entry['title']} - {entry['author']}")
        time.sleep(0.12)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)

    print(f"\nWrote {len(entries)} entries to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
