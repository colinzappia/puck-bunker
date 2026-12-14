// World Juniors 2027 hub data. Edit this file to update the page.
//
// HOW TO ENTER A SCORE (takes 10 seconds per game):
//   Find the game below by its id (e.g. "d26-can-sui") and add  score:[CANADA_GOALS, SWITZERLAND_GOALS]
//   in the same order the teams are listed. If it went to overtime or a shootout, also add  ot:"OT"  or  ot:"SO".
//   Example:  { id:"d26-can-sui", d:"2026-12-26", v:"EDM", mt:"17:00", t:["CAN","SUI"], score:[5,2] },
//   The standings tables fill in on their own once scores are in.
//
// Times are Mountain Time (Alberta local), 24-hour. The page converts to Eastern.
// v: "EDM" = Rogers Place, Edmonton. "RD" = Marchant Crane Centrium, Red Deer.
window.PB_WJ = {
  updated: "December 14, 2026",
  sourceNote: "Schedule per IIHF/Hockey Canada, as published by Elite Prospects and NHL.com. Russia is not taking part.",
  teams: {
    CAN: { name: "Canada", group: "B" }, CZE: { name: "Czechia", group: "B" }, LAT: { name: "Latvia", group: "B" },
    NOR: { name: "Norway", group: "B" }, SUI: { name: "Switzerland", group: "B" },
    USA: { name: "United States", group: "A" }, SWE: { name: "Sweden", group: "A" }, FIN: { name: "Finland", group: "A" },
    SVK: { name: "Slovakia", group: "A" }, GER: { name: "Germany", group: "A" }
  },
  games: [
    { id:"d26-cze-nor", d:"2026-12-26", v:"EDM", mt:"12:00", t:["CZE","NOR"] },
    { id:"d26-swe-fin", d:"2026-12-26", v:"RD",  mt:"14:30", t:["SWE","FIN"] },
    { id:"d26-can-sui", d:"2026-12-26", v:"EDM", mt:"17:00", t:["CAN","SUI"] },
    { id:"d26-usa-ger", d:"2026-12-26", v:"RD",  mt:"19:30", t:["USA","GER"] },
    { id:"d27-lat-cze", d:"2026-12-27", v:"EDM", mt:"12:00", t:["LAT","CZE"] },
    { id:"d27-svk-swe", d:"2026-12-27", v:"RD",  mt:"14:30", t:["SVK","SWE"] },
    { id:"d27-sui-nor", d:"2026-12-27", v:"EDM", mt:"17:00", t:["SUI","NOR"] },
    { id:"d27-ger-fin", d:"2026-12-27", v:"RD",  mt:"19:30", t:["GER","FIN"] },
    { id:"d28-svk-usa", d:"2026-12-28", v:"RD",  mt:"14:30", t:["SVK","USA"] },
    { id:"d28-can-lat", d:"2026-12-28", v:"EDM", mt:"17:00", t:["CAN","LAT"] },
    { id:"d29-sui-cze", d:"2026-12-29", v:"EDM", mt:"12:00", t:["SUI","CZE"] },
    { id:"d29-fin-usa", d:"2026-12-29", v:"RD",  mt:"14:30", t:["FIN","USA"] },
    { id:"d29-nor-can", d:"2026-12-29", v:"EDM", mt:"17:00", t:["NOR","CAN"] },
    { id:"d29-swe-ger", d:"2026-12-29", v:"RD",  mt:"19:30", t:["SWE","GER"] },
    { id:"d30-nor-lat", d:"2026-12-30", v:"EDM", mt:"13:00", t:["NOR","LAT"] },
    { id:"d30-ger-svk", d:"2026-12-30", v:"RD",  mt:"16:30", t:["GER","SVK"] },
    { id:"d31-lat-sui", d:"2026-12-31", v:"EDM", mt:"12:00", t:["LAT","SUI"] },
    { id:"d31-fin-svk", d:"2026-12-31", v:"RD",  mt:"14:30", t:["FIN","SVK"] },
    { id:"d31-cze-can", d:"2026-12-31", v:"EDM", mt:"17:00", t:["CZE","CAN"] },
    { id:"d31-usa-swe", d:"2026-12-31", v:"RD",  mt:"19:30", t:["USA","SWE"] }
  ],
  // Knockout rounds: matchups are set after the group stage (1A v 4B, 2A v 3B, 1B v 4A, 2B v 3A).
  knockout: [
    { d:"2027-01-02", v:"EDM", mt:"10:00", label:"Relegation game", note:"5th in Group A vs. 5th in Group B" },
    { d:"2027-01-02", v:"RD",  mt:"12:00", label:"Quarterfinal 1" },
    { d:"2027-01-02", v:"EDM", mt:"14:30", label:"Quarterfinal 2" },
    { d:"2027-01-02", v:"RD",  mt:"17:00", label:"Quarterfinal 3" },
    { d:"2027-01-02", v:"EDM", mt:"19:30", label:"Quarterfinal 4" },
    { d:"2027-01-04", v:"EDM", mt:"15:30", label:"Semifinal 1" },
    { d:"2027-01-04", v:"EDM", mt:"19:30", label:"Semifinal 2" },
    { d:"2027-01-05", v:"EDM", mt:"15:30", label:"Bronze medal game" },
    { d:"2027-01-05", v:"EDM", mt:"19:30", label:"Gold medal game" }
  ],
  // 2027 NHL Draft-eligible players to watch. status: "named" = on the announced roster,
  // "prelim" = on a preliminary roster (cuts still to come), "proj" = projected, roster not yet announced.
  prospects: [
    { name:"Landon DuPont", pos:"D", team:"Michigan (NCAA)", c:"CAN", status:"named", note:"Named to Canada's 22-man roster. theScore calls him the projected No. 1 pick in 2027." },
    { name:"Dima Zhilkin", pos:"F", team:"Saginaw Spirit (OHL)", c:"CAN", status:"named", note:"Named to Canada's roster. One of the top 2027 prospects, per NHL.com." },
    { name:"William Lacelle", pos:"G", team:"Nebraska Omaha (NCAA)", c:"CAN", status:"named", note:"One of two goalies on Canada's roster, and a chance to raise his stock." },
    { name:"Milan Sundström", pos:"C", team:"MoDo (Allsvenskan)", c:"SWE", status:"named", note:"6-foot-3, 17 years old and leading his team in scoring against men. Daily Faceoff has him eighth in its pre-tournament rankings." },
    { name:"Bosse Meijer", pos:"F", team:"", c:"SWE", status:"named", note:"Talked about as a potential top-10 pick. Was hurt in late November but expected to be ready." },
    { name:"Timothy Kazda", pos:"W", team:"Guelph Storm (OHL)", c:"SVK", status:"named", note:"Daily Faceoff sees a late first- to early second-round pick. Was MVP of the U-18s with 12 points in seven games." },
    { name:"Filip Kovalčík", pos:"D", team:"Drummondville (QMJHL)", c:"SVK", status:"named", note:"Played in last year's tournament at 16. On pace for just under 50 points in the QMJHL this season." },
    { name:"Sammy Nelson", pos:"F", team:"Notre Dame (NCAA)", c:"USA", status:"prelim", note:"The only draft-eligible skater on USA's 29-man preliminary roster. Final cuts are still to come." },
    { name:"Patrick Quinlan", pos:"G", team:"Notre Dame (NCAA)", c:"USA", status:"prelim", note:"One of three goalies on USA's preliminary roster." },
    { name:"Luca Santala", pos:"C", team:"Kitchener Rangers (OHL)", c:"FIN", status:"proj", note:"Projected for Finland, which hasn't named its roster. Scoring close to a point a game in the OHL." },
    { name:"Patrik Kerkola", pos:"G", team:"KalPa (Liiga)", c:"FIN", status:"proj", note:"Projected for Finland. He was the No. 3 goalie at last year's tournament." }
  ],
  rosterNotes: {
    CAN: "22 players named. Three spots are open but no NHL players are expected to fill them.",
    CZE: "Roster named Dec. 5. No draft-eligible players identified yet.",
    SWE: "Roster listed Dec. 11.",
    SVK: "28 players listed, to be cut down.",
    USA: "Preliminary roster of 29, with four cuts to come.",
    FIN: "Roster not yet announced."
  }
};
