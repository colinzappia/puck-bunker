"""Offline fixtures for international identity validation and disposable PostgreSQL."""
from pathlib import Path
import runpy
import sys
import unittest

worker = runpy.run_path(str(Path(__file__).with_name("tracker-import.py")))
prepare = worker["prepare"]
leagues = sorted(worker["LEAGUES"])


def fixture(i):
    name = f"Test O'Player {i}"
    return (dict(p=f"http://www.wikidata.org/entity/Q{i}", ep=str(i), name=name,
                 d="2008-09-16T00:00:00Z", precision="11", rank="http://wikiba.se/ontology#NormalRank"),
            dict(ep_id=i, name=name, league=leagues[i-1], team="Team d'essai"))


class International(unittest.TestCase):
    def test_eligibility(self):
        x, p = fixture(1)
        for d in ("2008-09-16T00:00:00Z", "2009-09-15"):
            self.assertEqual(len(prepare([dict(x,d=d)],[p])),1)
        for d in ("2008-09-15","2009-09-16","2009-02-29","2009","20090101",None,"2009-01-01Tunknown"):
            self.assertEqual(prepare([dict(x,d=d)],[p]),[])

    def test_uncertain(self):
        x, p = fixture(1)
        for changes in [dict(precision="9"),dict(rank="deprecated"),dict(name="Other"),
                        dict(p="bad"),dict(ep="None"),dict(ep=None)]:
            self.assertEqual(prepare([dict(x,**changes)],[p]),[])
        self.assertEqual(prepare([x,x],[p]),[])
        self.assertEqual(prepare([x],[p,p]),[])
        self.assertEqual(prepare([x,dict(x,p=x["p"].replace("http:","https:"),ep="2")],[p]),[])
        self.assertEqual(prepare([x],[dict(p,league="Unknown")]),[])

    def test_leagues(self):
        self.assertEqual(len(leagues),15)
        for i, league in enumerate(leagues,1):
            x,p = fixture(i)
            self.assertEqual(prepare([x],[p])[0]["league"],league.lower())


if __name__=="__main__":
    if sys.argv[1:] == ["--fixture"]:
        claims, players = zip(*(fixture(i) for i in range(1,len(leagues)+1)))
        print(worker["render_sql"](prepare(claims,players)))
    else:
        unittest.main()
