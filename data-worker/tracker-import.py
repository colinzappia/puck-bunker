"""Read private Wikidata statements on stdin and emit private SQL to stdout.
Never commit input or output. Match the owned tracker on both ID and name.
"""
import json
import os
import re
import sys
from datetime import date
from collections import Counter
from pathlib import Path

LEAGUES = {
    "U20 Nationell": "Sweden", "U18 Region": "Sweden", "SHL": "Sweden",
    "HockeyAllsvenskan": "Sweden", "U20 SM-sarja": "Finland",
    "NCAA": "USA", "Czechia U20": "Czechia", "Czech Extraliga": "Czechia",
    "Slovakia U20": "Slovakia", "U21-Elit": "Switzerland",
    "National League": "Switzerland", "DEL": "Germany", "KHL": "International",
    "MHL": "International", "VHL": "Russia",
}
RANKS = {"http://wikiba.se/ontology#NormalRank", "http://wikiba.se/ontology#PreferredRank"}


def entity(record):
    match = re.fullmatch(r"https?://www\.wikidata\.org/entity/(Q[1-9][0-9]*)", str(record.get("p")))
    return match[1] if match else None


def prepare(statements, players):
    counts = Counter(entity(x) for x in statements)
    ids = Counter(x.get("ep") for x in statements)
    by_id = {}
    for player in players:
        key = str(player.get("ep_id"))
        by_id[key] = player if key not in by_id else None

    rows = []
    for x in statements:
        qid, ep = entity(x), x.get("ep")
        if not qid or counts[qid] != 1 or not isinstance(ep, str) or not re.fullmatch("[1-9][0-9]*", ep):
            continue
        if ids[ep] != 1 or x.get("precision") != "11" or x.get("rank") not in RANKS:
            continue
        value = str(x.get("d"))
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(T00:00:00Z)?", value):
            continue
        try:
            dob = date.fromisoformat(value[:10])
        except ValueError:
            continue
        if not date(2008,9,16) <= dob <= date(2009,9,15):
            continue
        player = by_id.get(ep)
        if not player or not str(x.get("name") or "").strip() or player.get("name") != x["name"]:
            continue
        league = player.get("league")
        if league not in LEAGUES or not str(player.get("team") or "").strip():
            continue
        rows.append(dict(display_name=x["name"], birthdate=dob.isoformat(),
                         source_player_id=qid, league=league.lower(), label=league,
                         country=LEAGUES[league], team=player["team"], position=player.get("pos")))
    return rows


def render_sql(batch):
    if not 1 <= len(batch) <= 500:
        raise ValueError("Expected 1 to 500 verified matches")
    template = Path(__file__).with_suffix(".sql").read_text()
    return template.replace(":batch", "'" + json.dumps(batch).replace("'", "''") + "'")


if __name__ == "__main__":
    if os.getenv("PB_INTERNATIONAL_IMPORT_AUTHORIZED") != "yes":
        sys.exit("Confirm international data permission before generating private import SQL")
    with open("tracker/players_europe.json") as file:
        batch = prepare(json.load(sys.stdin), json.load(file)["players"])
    print(render_sql(batch))
