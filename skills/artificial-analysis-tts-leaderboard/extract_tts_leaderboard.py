#!/usr/bin/env python3
"""Read AA's global free TTS board, or parse a saved legacy leaderboard with --html."""
import argparse
import json
import math
import os
import re
import sys
from pathlib import Path
import urllib.request


def fetch_rows():
    key = os.environ.get("ARTIFICIAL_ANALYSIS_API_KEY")
    if not key:
        raise ValueError("Set ARTIFICIAL_ANALYSIS_API_KEY for the live board")
    request = urllib.request.Request("https://artificialanalysis.ai/api/v2/media/text-to-speech/models/free",
                                     headers={"x-api-key": key, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    pagination = payload.get("pagination", {}) if isinstance(payload, dict) else None
    if not isinstance(pagination, dict) or pagination.get("has_more") or pagination.get("total_pages", 1) != 1:
        raise ValueError("Expected a single AA TTS response, not an incomplete board")
    return payload.get("data")


def global_board(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("No AA TTS rows in data")
    board = []
    for position, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"Invalid AA TTS row {position}")
        creator = row.get("model_creator")
        if not isinstance(creator, dict) or not creator.get("name"):
            raise ValueError(f"Missing model_creator.name in AA TTS row {position}")
        for field in ("id", "name"):
            if not isinstance(row.get(field), str) or not row[field]:
                raise ValueError(f"Missing {field} in AA TTS row {position}")
        for field in ("elo", "ci_95"):
            if type(row.get(field)) not in (int, float) or not math.isfinite(row[field]):
                raise ValueError(f"Missing or invalid {field} in AA TTS row {position}")
        board.append(dict(id=row["id"], name=row["name"], creator=creator["name"],
                          elo=row["elo"], ci_95=row["ci_95"]))
    board.sort(key=lambda entry: entry["elo"], reverse=True)
    return [dict(rank=rank, **entry) for rank, entry in enumerate(board, 1)]


def extract_rsc_pushes(html: str) -> list[str]:
    """Extract RSC payload strings from the HTML."""
    return re.findall(
        r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', html, re.DOTALL
    )


def find_leaderboard_pushes(pushes: list[str]) -> list[str]:
    """Identify pushes that contain leaderboard model data."""
    results = []
    for push in pushes:
        if 'apiPricing' in push and 'formatted' in push and 'pricePer1MCharacters' in push:
            results.append(push)
    return results


def extract_models_from_push(push: str) -> list[dict]:
    """Extract all model entries from an RSC push payload.

    Uses the 'values' object for raw data since 'formatted' uses RSC
    references for some fields (prices, release dates) after rank ~9.
    """
    # Unescape RSC string encoding
    clean = push.replace('\\"', '"')

    models = []

    # Extract using values fields which always have raw data
    # Pattern matches the full formatted+values structure
    # Note: pricePer1MCharacters can be null for models without listed pricing
    pattern = (
        r'"formatted":\{"rank":(\d+),'  # display rank
        r'[^}]+\}'  # skip rest of formatted
        r',"values":\{'
        r'"id":"([^"]+)",'
        r'"name":"([^"]+)",'
        r'"url":"([^"]+)",'
        r'"rank":(\d+),'
        r'"elo":([0-9.]+),'
        r'"ci":"([^"]+)",'
        r'"appearances":(\d+),'
        r'"creator":\{"id":"[^"]+","name":"([^"]+)","logoUrl":"[^"]*","color":"[^"]*"\},'
        r'"released":("(?:[^"]*)"|null),'
        r'"openWeightsUrl":([^,]+),'
        r'"winRate":([0-9.]+),'
        r'"pricePer1MCharacters":(null|[0-9.]+)'
    )

    for match in re.finditer(pattern, clean):
        groups = match.groups()
        display_rank = int(groups[0])
        id_ = groups[1]
        name = groups[2]
        url = groups[3]
        _rank_idx = int(groups[4])
        elo = float(groups[5])
        ci = groups[6]
        appearances = int(groups[7])
        creator = groups[8]
        released_raw = groups[9]
        released = released_raw.strip('"') if released_raw != "null" else ""
        open_weights_url = groups[10]
        win_rate = float(groups[11])
        price_raw = groups[12]
        price = float(price_raw) if price_raw != "null" else None

        has_open_weights = open_weights_url not in ('null', 'false', '""')

        models.append({
            "rank": display_rank,
            "name": name,
            "creator": creator,
            "elo": round(elo, 2),
            "ci": ci,
            "win_rate_pct": round(win_rate * 100, 1),
            "appearances": appearances,
            "price_per_1m_chars": price,
            "released": released,
            "open_weights": has_open_weights,
            "url": f"https://artificialanalysis.ai{url}",
            "id": id_,
        })

    return models


def split_leaderboards(models: list[dict]) -> list[list[dict]]:
    """Split a flat list of models into separate leaderboards.

    Multiple leaderboard datasets are concatenated in a single RSC push.
    We detect boundaries by rank resets (rank drops back to a lower value).
    """
    if not models:
        return []

    leaderboards = []
    current = [models[0]]

    for m in models[1:]:
        if m["rank"] <= current[-1]["rank"] and m["rank"] <= 2:
            # Rank reset - new leaderboard starts
            leaderboards.append(current)
            current = [m]
        else:
            current.append(m)

    if current:
        leaderboards.append(current)

    return leaderboards


def extract_all_leaderboards(html: str) -> dict[str, list[dict]]:
    """Extract all leaderboards from the page HTML."""
    pushes = extract_rsc_pushes(html)
    lb_pushes = find_leaderboard_pushes(pushes)

    # Extract all models from all pushes, then split on rank resets
    all_models = []
    for push in lb_pushes:
        all_models.extend(extract_models_from_push(push))

    leaderboard_lists = split_leaderboards(all_models)

    # The first leaderboard is always Global (all categories, all accents).
    # Subsequent ones are combinations of:
    #   Categories: Entertainment, Knowledge Sharing, Assistants, Customer Service
    #   Accents: Global, US, UK
    # Exact order may change if the page is updated. Use the first (#1 model
    # and ELO) to identify specific leaderboards if needed.
    results = {}
    for i, lb in enumerate(leaderboard_lists):
        if i == 0:
            label = "global"
        else:
            label = f"variant_{i}"
        results[label] = lb

    return results


def print_leaderboard(name: str, models: list[dict]):
    """Print a formatted leaderboard table."""
    print(f"\n{'=' * 130}")
    print(f"  {name.upper().replace('_', ' ')} ({len(models)} models)")
    print(f"{'=' * 130}")
    header = (
        f"{'#':<4} {'Model':<35} {'Creator':<15} {'ELO':<8} {'CI':<10} "
        f"{'Win%':<7} {'$/1M':<10} {'OW':<4} {'Released':<12} {'Appearances'}"
    )
    print(header)
    print("-" * 130)
    for m in models:
        ow = "Y" if m["open_weights"] else ""
        price = f"${m['price_per_1m_chars']:.1f}" if m['price_per_1m_chars'] is not None else "N/A"
        print(
            f"{m['rank']:<4} {m['name']:<35} {m['creator']:<15} "
            f"{m['elo']:<8.1f} {m['ci']:<10} {m['win_rate_pct']:<7.1f} "
            f"{price:<10} {ow:<4} {m['released']:<12} "
            f"{m['appearances']}"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    parser.add_argument("--html", type=Path, help="Read a saved legacy HTML file offline")
    parser.add_argument("--leaderboard", "-l", default="global", help="global, or variant_N with --html")
    parser.add_argument("--all", "-a", action="store_true", help="All boards in a saved file")
    args = parser.parse_args()
    try:
        if args.html:
            boards = extract_all_leaderboards(args.html.read_text())
            if not boards or (not args.all and args.leaderboard not in boards):
                parser.error(f"No matching leaderboard in {args.html}; available: {', '.join(boards) or 'none'}")
            if args.json:
                print(json.dumps(boards if args.all else boards[args.leaderboard], indent=2))
            else:
                for name, models in boards.items():
                    if args.all or args.leaderboard == name:
                        print_leaderboard(name, models)
            return
        if args.all or args.leaderboard != "global":
            parser.error("The free API has no accent/category variants; use --html with a saved page")
        board = global_board(fetch_rows())
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print("Global only, ordinal rank by Elo. AA free has no price, release date, win rate, "
          "appearances, open weights or accent/category variants.", file=sys.stderr)
    if args.json:
        print(json.dumps(board, indent=2))
    else:
        print(f"{'#':<4} {'Model':<40} {'Creator':<22} {'Elo':>8} {'±95% CI':>8}")
        for row in board:
            print(f"{row['rank']:<4} {row['name']:<40} {row['creator']:<22} "
                  f"{row['elo']:>8} {row['ci_95']:>8}")


if __name__ == "__main__":
    main()
