// Heights (ft'in") and weights (lb) from NHL Central Scouting's 2027 Preliminary Players To Watch List (updated Oct 26, 2026).
// Used by the site pages (window.PB_BIO / window.pbBio) and by the report pages (require("../../ncs-bio.js")).
// To update: replace the list below when Central Scouting publishes new numbers. Keys are lower-case names without accents.
(function (root) {
  var BIO = {"aatu vuohijoki":["5'10.5\"",180],"abe barnett":["6'1.5\"",198],"adam hynek":["5'11.0\"",185],"adam israilov":["6'0.75\"",180],"adam konvalinka":["6'3.0\"",183],"adam nemec":["5'10.5\"",187],"aden bouchard":["6'0.25\"",187],"aj gladman":["6'5.5\"",230],"akseli virtanen":["5'11.0\"",176],"aleks kulemin":["6'3.0\"",190],"aleksandr sokolov":["6'2.0\"",195],"aleksei vlasov":["5'9.0\"",176],"alex campeau":["6'3.25\"",189],"alexander forrest":["5'11.5\"",165],"alexander kireyev":["5'10.0\"",176],"alexander laing":["6'2.0\"",202],"alexander ranert":["6'1.0\"",194],"alexander svitov":["6'3.5\"",182],"alexander thunblom":["6'1.0\"",181],"alexander woller":["6'4.0\"",210],"alexis guevin":["5'11.5\"",173],"alexis joseph":["6'4.25\"",207],"alfred norden":["6'4.0\"",205],"alvar soisalo":["6'2.0\"",185],"andrei nikolayev":["6'4.0\"",169],"andrei pustovoy":["6'3.0\"",201],"andrew mohesky":["6'4.75\"",206],"antoine provencher":["5'11.5\"",193],"anton langenskiold":["6'2.75\"",194],"artyom frolov":["6'2.0\"",183],"artyom katsuro":["6'0.0\"",183],"artyom mate":["6'2.5\"",196],"artyom mishin":["5'10.0\"",157],"arvid bystrom":["6'4.0\"",207],"axel pettersson":["6'3.0\"",185],"ayden huet":["6'2.5\"",209],"bastien michaud":["6'3.75\"",202],"becker wenkus":["6'1.5\"",195],"ben geiger":["6'3.0\"",188],"ben harvey":["5'10.75\"",190],"benjamin corso":["6'2.0\"",191],"benjamin nystrom":["6'2.5\"",197],"bennett byers":["6'1.25\"",160],"blake chorney":["6'0.25\"",200],"bogdan yakushevsky":["6'0.0\"",182],"bosse meijer":["5'10.0\"",168],"boston tait":["6'1.0\"",198],"braden horton":["6'2.25\"",185],"braidy wassilyn":["5'11.0\"",200],"brayden bennett":["6'0.0\"",195],"brenner lammens":["6'0.5\"",195],"brock chitaroni":["6'0.0\"",192],"brock cripps":["5'11.0\"",170],"brock england":["5'11.0\"",179],"brock stevenson":["5'11.25\"",172],"broden mcarthur":["5'11.0\"",192],"brody berard":["5'11.75\"",196],"brooks demars":["6'2.5\"",198],"caiden pellegrino":["5'9.0\"",169],"caine bickel":["5'10.0\"",166],"calder hamilton":["5'10.75\"",174],"camden jackson":["6'2.75\"",190],"cameron kuzma":["6'2.5\"",191],"camryn warren":["5'9.25\"",168],"carson scott":["6'3.5\"",175],"carsten leyerzapf":["6'3.0\"",190],"carter ernst":["6'0.25\"",186],"carter kunopaski":["6'1.25\"",212],"carter meyer":["6'1.0\"",176],"carter moen":["6'0.75\"",190],"cash christie":["6'1.75\"",172],"cash cruitt":["6'5.0\"",204],"channing goodwin":["6'1.0\"",170],"charlie kalldin":["5'10.25\"",172],"charlie mineman":["5'11.75\"",182],"charlie murata":["5'11.5\"",186],"charlie weiss":["6'1.25\"",170],"chase sewell":["6'6.25\"",210],"christian sundberg":["6'0.0\"",170],"christopher weiss":["6'3.25\"",205],"clement landry":["6'4.0\"",229],"cohen paquet":["6'3.25\"",198],"cohen williams":["6'3.25\"",209],"cole hajt":["6'5.75\"",196],"cole swanson":["5'11.75\"",184],"colin grubb":["5'11.75\"",187],"colt carter":["5'10.25\"",175],"colton lien":["6'3.25\"",187],"connor haffner":["6'3.0\"",197],"cooper campbell":["6'3.25\"",213],"cooper ernewein":["6'1.0\"",204],"cooper mcaslan":["6'2.0\"",200],"crew martinson":["6'2.25\"",191],"cruz reznik":["6'3.0\"",195],"dag henriksson":["6'3.0\"",203],"daniel fuchs":["6'0.0\"",168],"daniil butin":["6'0.25\"",180],"daniil savin":["6'2.0\"",194],"daniil yermolov":["6'2.0\"",183],"daniyar aibatov":["6'1.25\"",177],"dante d andrea":["5'11.25\"",180],"dario blengino":["6'1.0\"",180],"david bosco":["5'11.0\"",172],"david buchman":["5'11.0\"",180],"david huk":["6'1.5\"",206],"david vermirovsky":["6'4.25\"",182],"denis luzanov":["6'1.0\"",185],"denis pasler":["6'6.5\"",242],"denis toth":["6'0.0\"",183],"denis viedemann":["6'0.25\"",174],"derek petrovic":["6'2.0\"",161],"derik morin":["6'3.0\"",201],"deryk lemaire":["6'1.25\"",194],"diego gutierrez":["6'2.25\"",189],"dima zhilkin":["5'10.75\"",195],"dmitri savin":["6'2.5\"",188],"dmitry pavlov":["6'2.0\"",185],"dmitry tokmakov":["5'11.0\"",172],"dorian eklund aspe":["6'4.5\"",210],"douglas johnsson":["5'10.0\"",169],"drew roscoe":["6'7.5\"",206],"dylan mcfadyen":["6'3.0\"",170],"easton johnson":["6'0.75\"",192],"easton walos":["5'10.75\"",190],"egon ekberg":["6'0.0\"",172],"eli mckamey":["5'10.0\"",184],"eli winters":["6'4.0\"",187],"elisei ryabykin":["6'1.0\"",192],"ellioth lahtinen":["5'11.75\"",187],"eloan le gallic":["6'0.75\"",160],"eric tu":["6'3.0\"",195],"ethan gingeleskie":["5'10.25\"",165],"fabian salasca naas":["6'3.0\"",181],"fedor andreev":["6'3.0\"",199],"felix timraz westin":["6'6.0\"",209],"ferenc karsai":["6'5.0\"",211],"filip klima":["6'3.0\"",196],"filip kovalcik":["6'1.25\"",202],"filip wahlen":["6'2.0\"",170],"finn sears":["6'0.25\"",199],"freddie schneider":["5'11.25\"",168],"frederic bergeron":["6'0.25\"",183],"gavin burcar":["6'1.25\"",181],"gavin christie":["6'1.75\"",180],"gavin clark":["6'1.75\"",196],"gavin sattler":["6'0.0\"",184],"genc ula":["6'1.0\"",200],"gensen geldart":["6'2.25\"",178],"gerry dicunzolo":["5'9.75\"",168],"grady pichette":["6'2.5\"",203],"graham karlsen":["6'5.25\"",180],"grayson tash":["5'11.75\"",179],"grigori frolov":["6'0.0\"",187],"gunnar conboy":["6'3.75\"",195],"hagan bach":["6'1.75\"",193],"hampus zirath":["5'11.0\"",172],"harrison boettiger":["6'1.75\"",181],"henry skale":["6'4.0\"",205],"henry steele":["5'11.5\"",185],"hudson salvador":["6'0.25\"",181],"igor kuznetsov":["6'0.0\"",165],"ilari makinen":["6'3.0\"",203],"illarion babkin":["6'1.0\"",185],"ilya kolmakov":["6'0.25\"",182],"ilya kolomytsev":["5'9.0\"",163],"ilya kuzminykh":["6'0.5\"",188],"ilya troyanov":["6'3.0\"",176],"isac pagels":["6'1.0\"",178],"isak holtet":["6'2.0\"",174],"ivan chervyakov":["6'1.0\"",183],"ivan grebenyuk":["6'5.0\"",192],"ivan kovalenko":["6'2.5\"",207],"ivan ryabov":["5'9.0\"",154],"ilja nikitins":["5'11.25\"",185],"jaakko wycisk":["6'2.0\"",205],"jack johnson":["6'2.5\"",200],"jack o dell":["6'1.75\"",195],"jackson hendricks":["6'0.25\"",185],"jackson smith":["6'2.25\"",180],"jacob dumansky":["6'2.75\"",190],"jacoby weiner":["6'3.25\"",227],"jake boguniecki":["6'1.75\"",188],"jake murray":["6'2.5\"",200],"jake prunty":["5'10.25\"",166],"jake ritson":["6'0.0\"",190],"jakub husar":["6'1.75\"",190],"jakub polasek":["5'8.75\"",178],"jakub simoncic":["5'10.75\"",170],"james scantlebury":["5'9.0\"",173],"jamie glance":["5'10.5\"",184],"jan fodor":["6'0.0\"",179],"jan larys":["6'3.0\"",175],"jannes schreiber":["6'1.75\"",197],"jaroslav martinek":["6'4.5\"",190],"jaxon jacobson":["5'10.0\"",193],"jaxon pisani":["6'0.75\"",181],"jeremi virtanen":["5'11.0\"",179],"jeremy turcot":["6'3.75\"",178],"jesse debruyn":["6'0.5\"",196],"jesse pahkamaa":["6'1.25\"",181],"jesse suopanki":["6'0.0\"",168],"joakim torvinen":["5'11.0\"",180],"joaquin geras":["6'0.75\"",189],"joel ikonen":["6'0.25\"",190],"johannes jaako":["6'1.25\"",202],"johnny mclaughlin":["6'0.0\"",185],"jon kavcic":["6'2.75\"",192],"jonah neuenschwander":["6'3.25\"",185],"jonas frostestad gulbrandsen":["6'5.5\"",226],"jonas schwarz":["5'11.0\"",172],"jonas vanicek":["6'1.0\"",176],"jonathan cremonese":["6'3.0\"",172],"joonas lehtinen":["6'3.5\"",181],"josef suchy":["6'2.75\"",204],"joseph erickson":["6'4.25\"",204],"juho kuisma":["6'1.25\"",217],"justin beaulieu":["5'11.5\"",175],"juuso fredrikson":["6'3.0\"",198],"kade stengrim":["6'4.0\"",206],"kaden aucoin":["6'1.5\"",192],"kaden mcgregor":["5'11.75\"",185],"kane barch":["5'11.5\"",195],"kaspars gabriels konrads":["6'8.0\"",216],"kayden stroeder":["6'0.25\"",170],"keaton ardagh":["6'0.5\"",192],"kellan case o leary":["5'10.75\"",154],"kevin tornblom":["6'1.0\"",172],"kirill burmistrov":["6'0.0\"",159],"kirill shcherbakov":["6'1.0\"",183],"kirill teplyakov":["6'0.0\"",154],"kohyn eshkawkogan":["5'10.25\"",184],"konsta rautio":["6'1.0\"",183],"kristers plepis":["6'4.75\"",198],"krystof stepanek":["6'3.5\"",172],"krystof vrbata":["6'0.0\"",174],"kurt beck":["6'1.5\"",201],"landon dupont":["5'11.0\"",192],"lauri kouhia":["5'11.75\"",191],"leevi kantola":["5'10.0\"",176],"lenni kokkonen":["6'1.5\"",194],"leonards aleksandrs grundmanis":["6'4.5\"",225],"leonid onishchuk":["6'3.0\"",165],"levi harper":["5'11.75\"",180],"liam armit":["6'1.5\"",174],"liron pellizzari":["6'2.0\"",210],"logan anderson":["5'11.5\"",185],"lou bachler":["6'4.0\"",194],"loui karlsson":["5'10.0\"",176],"louis etienne halley":["6'4.25\"",204],"love lorentzon":["6'0.0\"",170],"loik gariepy":["5'11.5\"",178],"luca jarvis":["6'0.0\"",188],"luca santala":["6'2.0\"",190],"ludvig vestman":["5'9.25\"",187],"luka dolzan":["6'6.0\"",203],"lukas hajek":["5'10.0\"",165],"lukas kachlir":["5'8.5\"",160],"luke warrener":["6'3.75\"",194],"luukas kokkonen":["5'9.5\"",176],"malik l italien":["6'3.25\"",203],"mans josbrant":["5'11.0\"",181],"marcus laraque":["6'4.5\"",229],"marek hrabina":["6'0.0\"",182],"mark pape":["6'0.0\"",185],"marshall paul":["6'1.75\"",213],"mason hriczov":["6'2.75\"",202],"matas janulis":["6'1.75\"",196],"matej kucera":["5'10.5\"",172],"mathis paull":["6'2.75\"",195],"mathys fortin":["6'4.25\"",184],"matthew henderson":["5'11.75\"",178],"matthew perreault":["5'11.5\"",183],"matus valek":["6'1.0\"",167],"matvey karasyov":["6'1.0\"",183],"matyas cancik":["5'9.75\"",181],"max aronson":["6'0.5\"",170],"max calce":["5'10.75\"",190],"max cullen":["5'11.75\"",176],"max delisle":["6'0.25\"",188],"max jarventie":["5'11.0\"",168],"max mares":["6'6.5\"",234],"max poikela":["6'1.5\"",186],"max syrjalainen":["6'4.0\"",187],"maxim kupriyanov":["6'1.0\"",158],"maxim malikov":["6'5.0\"",183],"maxim simko":["5'10.75\"",170],"maximilliam vatn aas":["6'2.5\"",170],"melichar kovar":["6'3.5\"",201],"michal hartl":["6'0.25\"",196],"michal jordan":["5'11.5\"",175],"michal lazovsky":["6'0.25\"",168],"michal sebesta":["6'0.0\"",163],"michel myloserdnyy":["6'6.75\"",229],"mikhail bulgakov":["6'2.0\"",179],"milan sundstrom":["6'2.25\"",207],"milo helte":["5'11.0\"",173],"mio forssell":["6'0.0\"",143],"miron karpov":["6'1.0\"",176],"miron tatsi":["5'11.0\"",174],"miroslav kalousek":["6'0.0\"",188],"miska liljeberg":["6'0.25\"",184],"nathaniel chizik":["6'3.75\"",211],"nazar privalov":["6'4.25\"",227],"nicko zakk havel":["6'4.25\"",186],"niilo hinno":["6'0.0\"",177],"nikita bloch":["5'11.25\"",190],"nikita koltsov":["5'11.0\"",148],"nikita silyutin":["6'0.0\"",196],"niklas borgstrom":["5'9.5\"",164],"noa nsonsa kitala":["6'2.0\"",168],"noah davidson":["6'2.5\"",215],"noah laus":["6'0.75\"",200],"noam aebischer":["6'1.25\"",183],"noel bosshard":["6'2.0\"",170],"noel nord":["6'0.0\"",181],"noel stenlund":["5'11.0\"",183],"nolan fitzhenry":["5'11.0\"",175],"nolan snyder":["5'11.0\"",180],"nolen geerdes":["5'11.25\"",190],"odin vauhkonen":["6'1.0\"",187],"oliver andrle":["5'10.5\"",188],"oliver botka":["6'1.5\"",172],"oliver bryks":["6'2.5\"",181],"oliver mckinney":["5'9.25\"",172],"oliver ozogany":["6'1.5\"",201],"oliver sundberg":["5'11.25\"",175],"olle karlsson":["5'11.75\"",178],"olle lundstrom":["6'4.0\"",198],"olle tornqvist":["5'11.0\"",184],"olle willen":["6'0.0\"",163],"olle zetterstedt":["5'10.5\"",181],"olli kylmala":["5'11.75\"",170],"oscar blom":["5'10.0\"",166],"oskar konobelj":["6'3.5\"",193],"oskari kuusisto":["6'2.0\"",196],"oskars luks":["6'4.25\"",213],"owen hayden":["6'6.25\"",207],"paavo laine":["6'0.0\"",168],"parker stockseth":["6'2.0\"",191],"patrick deniger":["6'2.5\"",187],"patrik joensuu":["5'10.75\"",172],"patrik polacek":["6'5.0\"",196],"patrik rychlik":["5'10.25\"",176],"paul sintschnig":["6'1.0\"",181],"pavel martinu":["6'4.75\"",222],"pepe rene kretzschmar":["6'2.75\"",201],"peter green":["6'0.0\"",190],"petr novozhilov":["6'2.5\"",205],"petr tomek":["5'10.0\"",165],"petteri vilhunen":["6'0.0\"",187],"phenwick maclean":["6'2.0\"",179],"prabh bhathal":["6'1.75\"",214],"rafael courchesne":["6'3.25\"",195],"rasmus miilunpohja":["5'10.75\"",169],"rennick hendrickson":["5'11.0\"",165],"rhett sather":["6'0.0\"",173],"richard halas":["5'9.5\"",164],"riley zupfer":["6'0.0\"",181],"roberts naudins":["6'5.75\"",210],"rocco pelosi":["5'11.0\"",180],"roman kozhevnikov":["6'2.0\"",201],"roni kuukasjarvi":["6'1.5\"",173],"royden smith":["6'4.25\"",205],"ruslan umerov":["6'0.0\"",187],"ryan kaczynski":["6'3.0\"",184],"ryerson edgar":["5'11.0\"",170],"rylan hanson":["6'2.0\"",192],"ryland rooney":["6'2.0\"",185],"sam pandolfo":["6'4.5\"",204],"sam roberts":["6'1.0\"",190],"sammy nelson":["6'2.5\"",193],"samuel heikkinen":["6'0.5\"",158],"seamus dillon":["6'0.5\"",174],"sean zuffa":["6'3.5\"",198],"sebastian charvat":["6'4.5\"",185],"sebastian mogull":["6'1.0\"",190],"semyon gerasimov":["5'11.0\"",201],"sergei skvortsov":["6'0.0\"",163],"sergei sokolkin":["5'10.0\"",143],"sergei zatsepin":["6'4.0\"",179],"shaeffer gordon carroll":["6'0.0\"",195],"simon belohorsky":["6'1.0\"",163],"simon sejc":["5'11.0\"",174],"stepan dmitriyev":["6'0.0\"",150],"stepan tomka":["6'3.5\"",203],"stephen cover":["5'10.25\"",190],"strider carhart":["6'1.5\"",197],"svante forsman":["6'1.0\"",170],"tadeas schejbal":["6'2.0\"",165],"thaddeus mcmahon":["5'10.75\"",180],"theo berggren":["6'0.0\"",174],"theodor janosek":["5'11.0\"",180],"thomas charbonneau":["6'2.25\"",186],"tim hartmann":["5'11.75\"",158],"tim lindstein":["6'3.0\"",179],"tim noah trussel":["6'0.0\"",182],"timothy kazda":["6'0.75\"",194],"tom bjurman":["6'1.25\"",190],"tom prahl":["6'3.0\"",190],"tomas selic":["6'3.25\"",198],"tomass rutulis":["6'0.75\"",200],"trevor daley jr":["5'10.0\"",185],"ty bergeron":["6'1.5\"",200],"tyler hinde":["6'3.0\"",173],"tyler martyniuk":["6'0.75\"",200],"vaclav pitter":["6'0.0\"",165],"valeri nikonov":["6'3.0\"",218],"viktor almtorp":["6'5.0\"",194],"vilgot liden":["5'11.0\"",194],"vilgot nygren":["6'0.5\"",186],"viliam pikna":["6'4.0\"",185],"ville finnstrom":["6'4.0\"",194],"vilmer salen forsberg":["6'5.0\"",222],"vladimir karabaev":["6'4.0\"",212],"vladimir shtyrkhunov":["6'0.0\"",171],"vladislav chapayev":["6'1.0\"",165],"vojtech svancar":["5'10.5\"",188],"wiggo forsberg":["6'0.25\"",171],"william dube":["6'1.0\"",181],"william lacelle":["6'1.5\"",190],"william matte":["6'7.0\"",211],"yaroslav builov":["5'10.0\"",150],"yaroslav dyominsky":["6'0.0\"",185],"yaroslav tkachyov":["6'0.0\"",176],"yaroslav trofimov":["5'10.0\"",161],"yaroslav vetrov":["6'2.0\"",183],"yegor batsokin":["6'6.25\"",204],"yegor devyatov":["6'1.0\"",163],"yegor trofimchuk":["5'11.0\"",181],"yelverton lindberg steen":["5'9.75\"",180],"yevgeni yakunin":["6'3.0\"",194],"zack arsenault":["5'11.25\"",185],"zhoe kristof muissu":["6'2.75\"",216],"aleksey kulemin":["6'3.0\"",190],"dimian zhilkin":["5'10.75\"",195],"artem katsuro":["6'0.0\"",183],"maxmilian mares":["6'6.5\"",234],"andrei nikolaev":["6'4.0\"",169],"finnegan sears":["6'0.25\"",199],"nate chizik":["6'3.75\"",211],"trevor daley":["5'10.0\"",185],"charles murata":["5'11.5\"",186],"dmitry savin":["6'2.5\"",188],"gerald dicunzolo":["5'9.75\"",168],"alex forrest":["5'11.5\"",165],"artem mate":["6'2.5\"",196],"kellan o leary":["5'10.75\"",154]};
  var SUPABASE_URL = "https://bwexpvzstgkllkjaitzy.supabase.co";
  var SUPABASE_KEY = "sb_publishable_AqjW7wYPhZ6OTpM1W-jVew_1L18nkZE";
  var TABLE = "puckbunker_player_bio";
  var fileKeys = {}; Object.keys(BIO).forEach(function (k) { fileKeys[k] = true; });
  var manual = {};   // numbers typed in on the admin page (table puckbunker_player_bio), these win over the file

  function key(s) { return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, " ").trim(); }
  // "DuPont, Landon" -> "Landon DuPont"
  function flip(name) {
    name = String(name || "");
    if (name.indexOf(",") > -1) { var c = name.split(","); name = c.slice(1).join(" ") + " " + c[0]; }
    return name;
  }
  function nameKey(name) { return key(flip(name)); }

  // Fallback index: first initial + last word, used only when every player with it has the same numbers
  // (so "D. Zhilkin" or "Dima Zhilkin" still finds "Dimian Zhilkin", but two Smiths never mix).
  var short = {};
  function buildShort() {
    short = {};
    Object.keys(BIO).forEach(function (k) {
      var p = k.split(" "); if (p.length < 2) return;
      var s = p[0].charAt(0) + " " + p[p.length - 1];
      var v = BIO[k], o = short[s] === undefined ? undefined : (short[s] && BIO[short[s]]);
      short[s] = o === undefined ? k : (o && o[0] === v[0] && o[1] === v[1] ? short[s] : null);
    });
  }
  buildShort();

  // Returns [height, weight] or null.
  function find(name) {
    var k = nameKey(name); if (!k) return null;
    if (BIO[k]) return BIO[k];
    var p = k.split(" ");
    if (p.length >= 2) {
      var s = p[0].charAt(0) + " " + p[p.length - 1];
      if (short[s]) return BIO[short[s]];
    }
    return null;
  }
  // Height rounded to the nearest inch, like the rest of the hockey press: 6'1.25" -> 6'1"
  function ht(h) {
    var m = /^(\d+)'(\d+(?:\.\d+)?)"$/.exec(h || ""); if (!m) return h || "";
    var f = +m[1], i = Math.round(+m[2]); if (i === 12) { f += 1; i = 0; }
    return f + "'" + i + '"';
  }
  // "6'1" · 194 lb", or "" when we have no numbers for the player.
  function text(name) { var b = find(name); return b ? ht(b[0]) + " · " + b[1] + " lb" : ""; }

  // Put the admin-entered rows on top of the file. rows: [{name_key, name, height, weight}]
  function merge(rows) {
    manual = {};
    (rows || []).forEach(function (r) {
      if (!r || !r.name_key || !r.height || !r.weight) return;
      manual[r.name_key] = { name: r.name, height: r.height, weight: +r.weight };
    });
    Object.keys(manual).forEach(function (k) { BIO[k] = [manual[k].height, manual[k].weight]; });
    buildShort();
  }
  // Browser: db is the site's Supabase client. Resolves either way, and never holds a page up for long.
  var loading = null;
  function load(db) {
    if (loading) return loading;
    loading = new Promise(function (resolve) {
      var done = false; function fin() { if (!done) { done = true; resolve(api); } }
      setTimeout(fin, 3500);
      try {
        if (!db) return fin();
        db.from(TABLE).select("*").then(function (r) { if (r && !r.error) merge(r.data); fin(); }, fin);
      } catch (e) { fin(); }
    });
    return loading;
  }
  // Server (report pages): one small request, remembered for 5 minutes.
  var serverAt = 0;
  function loadServer() {
    if (Date.now() - serverAt < 300000) return Promise.resolve(api);
    serverAt = Date.now();
    var ctl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var t = ctl ? setTimeout(function () { ctl.abort(); }, 2500) : null;
    return fetch(SUPABASE_URL + "/rest/v1/" + TABLE + "?select=*", { headers: { apikey: SUPABASE_KEY, Authorization: "Bearer " + SUPABASE_KEY }, signal: ctl ? ctl.signal : undefined })
      .then(function (r) { return r.ok ? r.json() : []; })
      .then(function (rows) { merge(rows); }, function () { serverAt = 0; })
      .then(function () { if (t) clearTimeout(t); return api; });
  }
  // For the admin page: where do a player's numbers come from?
  function source(name) {
    var k = nameKey(name); if (manual[k]) return "manual";
    if (fileKeys[k] && BIO[k]) return "file";
    return find(name) ? "file" : null;
  }

  var api = { data: BIO, find: find, ht: ht, text: text, key: key, nameKey: nameKey, merge: merge, load: load, loadServer: loadServer, source: source, manual: function () { return manual; } };
  root.PB_BIO = BIO; root.pbBio = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
