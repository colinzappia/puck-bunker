"""Read private Wikidata statements on stdin and emit private SQL to stdout.
Never commit input or output. Match the owned tracker on both ID and name.
"""
import json
import sys
from datetime import date
from collections import Counter

LEAGUES = {"U20 Nationell":"Sweden", "U20 SM-sarja":"Finland",
           "NCAA":"USA", "Czechia U20":"Czechia", "KHL":"International"}

def prepare(statements, players):
    counts = Counter(x["p"] for x in statements)
    ids = Counter(x.get("ep") for x in statements)
    rows = []
    for x in statements:
        if counts[x["p"]] != 1 or not x.get("ep") or ids[x["ep"]] != 1:
            continue
        if x["precision"] != "11" or not x["rank"].endswith(("#NormalRank","#PreferredRank")):
            continue
        dob = date.fromisoformat(x["d"].split("T")[0])
        if not date(2008,9,16) <= dob <= date(2009,9,15):
            continue
        matches = [p for p in players if str(p.get("ep_id")) == x["ep"]]
        if len(matches)!=1 or matches[0]["name"]!=x["name"]:
            continue
        player=matches[0]
        league=player["league"]
        if league not in LEAGUES or not player.get("team"):
            continue
        rows.append(dict(display_name=x["name"],birthdate=dob.isoformat(),
                         source_player_id=x["p"].split("/")[-1],league=league.lower(),
                         label=league,country=LEAGUES[league],team=player["team"],position=player.get("pos")))
    return rows

if __name__=="__main__":
    with open("tracker/players_europe.json") as file:
        batch=prepare(json.load(sys.stdin),json.load(file)["players"])
    if not batch:
        sys.exit("No verified matches")
    with open("data-worker/tracker-import.sql") as file:
        print(file.read().replace(":batch","'"+json.dumps(batch).replace("'","''")+"'"))
