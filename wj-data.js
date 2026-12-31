// World Juniors 2027 hub data. Edit this file to update the page.
//
// SCORES NOW COME FROM THE ADMIN PAGE: log in to admin.html, open "World Juniors Scores", type the score, press Save.
// The page picks it up straight away, no file edit or deploy. Scores typed below still work as a backup, and a
// score saved in admin.html wins if both exist.
//
// OLD WAY (still works): find the game below by its id and add a score.
//   Find the game below by its id (e.g. "d26-can-sui") and add  score:[CANADA_GOALS, SWITZERLAND_GOALS]
//   in the same order the teams are listed. If it went to overtime or a shootout, also add  ot:"OT"  or  ot:"SO".
//   Example:  { id:"d26-can-sui", d:"2026-12-26", v:"EDM", mt:"17:00", t:["CAN","SUI"], score:[5,2] },
//   The standings tables fill in on their own once scores are in.
//
// Times are Mountain Time (Alberta local), 24-hour. The page converts to Eastern.
// v: "EDM" = Rogers Place, Edmonton. "RD" = Marchant Crane Centrium, Red Deer.
window.PB_WJ = {
  updated: "December 31, 2026",
  sourceNote: "Schedule per IIHF/Hockey Canada, as published by Elite Prospects and NHL.com. Russia is not taking part.",
  teams: {
    CAN: { name: "Canada", group: "B" }, CZE: { name: "Czechia", group: "B" }, LAT: { name: "Latvia", group: "B" },
    NOR: { name: "Norway", group: "B" }, SUI: { name: "Switzerland", group: "B" },
    USA: { name: "United States", group: "A" }, SWE: { name: "Sweden", group: "A" }, FIN: { name: "Finland", group: "A" },
    SVK: { name: "Slovakia", group: "A" }, GER: { name: "Germany", group: "A" }
  },
  games: [
    { id:"d26-cze-nor", d:"2026-12-26", v:"EDM", mt:"12:00", t:["CZE","NOR"], score:[8,3] },
    { id:"d26-swe-fin", d:"2026-12-26", v:"RD",  mt:"14:30", t:["SWE","FIN"], score:[2,5] },
    { id:"d26-can-sui", d:"2026-12-26", v:"EDM", mt:"17:00", t:["CAN","SUI"], score:[7,3] },
    { id:"d26-usa-ger", d:"2026-12-26", v:"RD",  mt:"19:30", t:["USA","GER"], score:[6,3] },
    { id:"d27-lat-cze", d:"2026-12-27", v:"EDM", mt:"12:00", t:["LAT","CZE"], score:[1,4] },
    { id:"d27-svk-swe", d:"2026-12-27", v:"RD",  mt:"14:30", t:["SVK","SWE"], score:[2,5] },
    { id:"d27-sui-nor", d:"2026-12-27", v:"EDM", mt:"17:00", t:["SUI","NOR"], score:[3,2], ot:"OT" },
    { id:"d27-ger-fin", d:"2026-12-27", v:"RD",  mt:"19:30", t:["GER","FIN"], score:[2,5] },
    { id:"d28-svk-usa", d:"2026-12-28", v:"RD",  mt:"14:30", t:["SVK","USA"], score:[3,4] },
    { id:"d28-can-lat", d:"2026-12-28", v:"EDM", mt:"17:00", t:["CAN","LAT"], score:[8,1] },
    { id:"d29-sui-cze", d:"2026-12-29", v:"EDM", mt:"12:00", t:["SUI","CZE"], score:[1,4] },
    { id:"d29-fin-usa", d:"2026-12-29", v:"RD",  mt:"14:30", t:["FIN","USA"], score:[1,2], ot:"OT" },
    { id:"d29-nor-can", d:"2026-12-29", v:"EDM", mt:"17:00", t:["NOR","CAN"], score:[1,7] },
    { id:"d29-swe-ger", d:"2026-12-29", v:"RD",  mt:"19:30", t:["SWE","GER"], score:[2,1] },
    { id:"d30-nor-lat", d:"2026-12-30", v:"EDM", mt:"13:00", t:["NOR","LAT"], score:[2,3] },
    { id:"d30-ger-svk", d:"2026-12-30", v:"RD",  mt:"16:30", t:["GER","SVK"], score:[2,3], ot:"OT" },
    { id:"d31-lat-sui", d:"2026-12-31", v:"EDM", mt:"12:00", t:["LAT","SUI"] },
    { id:"d31-fin-svk", d:"2026-12-31", v:"RD",  mt:"14:30", t:["FIN","SVK"] },
    { id:"d31-cze-can", d:"2026-12-31", v:"EDM", mt:"17:00", t:["CZE","CAN"] },
    { id:"d31-usa-swe", d:"2026-12-31", v:"RD",  mt:"19:30", t:["USA","SWE"] }
  ],
  // Knockout rounds: matchups are set after the group stage (1A v 4B, 2A v 3B, 1B v 4A, 2B v 3A).
  knockout: [
    { d:"2027-01-02", v:"EDM", mt:"10:00", id:"ko-rel", t:["NOR","GER"], label:"Relegation game" },
    { d:"2027-01-02", v:"RD",  mt:"12:00", id:"ko-qf1", label:"Quarterfinal 1" },
    { d:"2027-01-02", v:"EDM", mt:"14:30", id:"ko-qf2", label:"Quarterfinal 2" },
    { d:"2027-01-02", v:"RD",  mt:"17:00", id:"ko-qf3", label:"Quarterfinal 3" },
    { d:"2027-01-02", v:"EDM", mt:"19:30", id:"ko-qf4", label:"Quarterfinal 4" },
    { d:"2027-01-04", v:"EDM", mt:"15:30", id:"ko-sf1", label:"Semifinal 1" },
    { d:"2027-01-04", v:"EDM", mt:"19:30", id:"ko-sf2", label:"Semifinal 2" },
    { d:"2027-01-05", v:"EDM", mt:"15:30", id:"ko-bronze", label:"Bronze medal game" },
    { d:"2027-01-05", v:"EDM", mt:"19:30", id:"ko-gold", label:"Gold medal game" }
  ],
  // 2027 NHL Draft-eligible players to watch. status: "named" = on the announced or final roster,
  // "prelim" = on a preliminary roster (cuts still to come), "proj" = projected, roster not yet announced.
  prospects: [
    { name:"Landon DuPont", pos:"D", team:"Michigan (NCAA)", c:"CAN", status:"named", note:"The projected No. 1 pick in 2027. Two goals and 17 assists in 16 games as a freshman, and he leads Michigan in ice time at just over 20 minutes a night." },
    { name:"Dima Zhilkin", pos:"F", team:"Saginaw Spirit (OHL)", c:"CAN", status:"named", note:"Saginaw's captain, with 22 goals and 45 points in 30 games. Talked about as a potential No. 2 pick." },
    { name:"William Lacelle", pos:"G", team:"Nebraska Omaha (NCAA)", c:"CAN", status:"named", note:"One of two goalies on Canada's roster, behind Jack Ivankovic. A chance to raise his stock." },
    { name:"Milan Sundström", pos:"C", team:"MoDo (Allsvenskan)", c:"SWE", status:"named", note:"A 6-foot-3 playmaker with 21 points in 24 games against men, seven points short of the all-time U-18 record in the Allsvenskan." },
    { name:"Bosse Meijer", pos:"C", team:"Frölunda (SHL)", c:"SWE", status:"named", note:"Hands, hockey sense and off-puck play. Has 10 points in 23 SHL games and eight at last spring's U-18s. Was hurt in late November." },
    { name:"Jonah Neuenschwander", pos:"C", team:"Biel (Swiss NL)", c:"SUI", status:"named", note:"A 6-foot-3 two-way centre playing his third World Juniors at 17. Expected to play in every situation for Switzerland." },
    { name:"Timothy Kazda", pos:"W", team:"Guelph Storm (OHL)", c:"SVK", status:"named", note:"MVP of last spring's U-18s with 12 points in seven games. Eight goals and 16 points in 27 OHL games this season." },
    { name:"Filip Kovalčík", pos:"D", team:"Drummondville (QMJHL)", c:"SVK", status:"named", note:"A strong skater and puck mover who is also sound defensively. On pace for just under 50 points in the QMJHL and likely on Slovakia's top pair." },
    { name:"Luca Santala", pos:"C", team:"Kitchener Rangers (OHL)", c:"FIN", status:"named", note:"Fifteen goals and 26 points in 30 OHL games. Named to Finland's final roster and likely to get middle-six minutes." },
    { name:"Lenni Kokkonen", pos:"D", team:"Kärpät U20 (Finland)", c:"FIN", status:"named", note:"A smart, defensively sound right-shot puck mover who splits time between the U-20 team and the top league. Named to Finland's final roster." },
    { name:"Patrik Kerkola", pos:"G", team:"IPK (Mestis)", c:"FIN", status:"named", note:"The only returnee in Finland's goalie group, and he's a re-entry prospect. Finland's goaltending, between him and Jooa Sammalniemi, could decide its gold-medal chances." },
    { name:"Petr Tomek", pos:"F", team:"Karlovy Vary (Czech Extraliga)", c:"CZE", status:"named", note:"Born in October 2008 and a captain of last spring's U-18 bronze team. Hockey sense and loose-puck skills, but at 5-foot-9 he needs to add strength." },
    { name:"Lukáš Kachlíř", pos:"D", team:"Liberec (Czech Extraliga)", c:"CZE", status:"named", note:"A 5-foot-8 right-shot puck mover who was dynamic at the Hlinka Gretzky Cup. Brings speed and offence from the back end." },
    { name:"Michal Šebesta", pos:"F", team:"Vítkovice (Czech Extraliga)", c:"CZE", status:"named", note:"Born in December 2008, so 2027 is his first draft-eligible year. Plays in the Czech top league with Vítkovice." },
    { name:"Sammy Nelson", pos:"C", team:"Notre Dame (NCAA)", c:"USA", status:"named", note:"Made USA's final 25. A 6-foot-2 centre who drives play and creates chances, with seven points in 16 games as a freshman. Gets about 20 minutes a night." },
    { name:"Patrick Quinlan", pos:"G", team:"Notre Dame (NCAA)", c:"USA", status:"named", note:"One of three goalies on USA's final roster, with Brady Knowling and Ryder Fetterolf." },
    { name:"Max Calce", pos:"C", team:"Brantford Bulldogs (OHL)", c:"GER", status:"named", note:"The youngest goal scorer in DEL history. Moved from Mannheim to Brantford in November and has four points in his first six OHL games. Smart, skilled and relentless with a good shot." },
    { name:"Leonards Aleksandrs Grundmanis", pos:"D", team:"Charlottetown Islanders (QMJHL)", c:"LAT", status:"named", note:"A 6-foot-4 left-shot defender who is hard to move around the net. Scouts want to see more shooting. Latvia will lean on him for tough minutes." },
    { name:"Oskars Lūks", pos:"D", team:"", c:"LAT", status:"named", note:"A 6-foot-5 left-shot defender who skates well for his size and is responsible defensively. Light on offence." },
    { name:"Roberts Naudiņš", pos:"W", team:"WHL", c:"LAT", status:"named", note:"A 6-foot-7 winger with a big wrist shot. Had a slow first half and is looking to rebuild his stock." },
    { name:"Jonas Frostestad Gulbrandsen", pos:"C", team:"Sarnia Sting (OHL)", c:"NOR", status:"named", note:"A 6-foot-6 power forward. Most likely a depth forward at the next level." }
  ],
  rosterNotes: {
    CAN: "22 players named Dec. 7. Hockey Canada can still add one forward, one defenseman and one goalie until the day before the gold-medal game.",
    CZE: "25 players named: 14 forwards, eight defensemen and three goalies.",
    SWE: "25 players named. Stenberg, Björck and Frondell are staying in the NHL.",
    SVK: "Roster previewed Dec. 14. We haven't confirmed whether more cuts are coming.",
    USA: "Final 25 named Dec. 23. J.P. Hurlbert and Blake Fiddler were the last cuts. Will Horcoff and Charlie Trethewey are out injured.",
    FIN: "Final 25 named: 14 forwards, eight defensemen and three goalies.",
    LAT: "Defenseman Alberts Šmits and forward Olivers Mūrnieks are unavailable.",
    SUI: "Jonah Neuenschwander is the only draft-eligible player we've identified.",
    GER: "Max Calce is the only draft-eligible player we've identified.",
    NOR: "Jonas Frostestad Gulbrandsen is the only draft-eligible player we've identified."
  }
};
