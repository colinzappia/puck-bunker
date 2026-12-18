// Private preview only. No database credentials in the browser.
const URL_BASE="https://bwexpvzstgkllkjaitzy.supabase.co";
const KEY="sb_publishable_AqjW7wYPhZ6OTpM1W-jVew_1L18nkZE";
module.exports=async(req,res)=>{
 const send=(status,data)=>{res.statusCode=status;res.setHeader("Content-Type","application/json");res.setHeader("Cache-Control","no-store");res.end(JSON.stringify(data))};
 if(req.method!=="GET")return send(405,{error:"GET only"});
 const allow=(process.env.PB_DIRECTORY_ALLOWED_EMAILS||"").split(",").map(x=>x.trim().toLowerCase()).filter(Boolean);
 if(!allow.length||process.env.PB_DIRECTORY_ENABLED!=="yes")return send(503,{error:"Private directory not enabled"});
 const token=(req.headers.authorization||"").match(/^Bearer (.+)$/i)?.[1];
 if(!token)return send(401,{error:"Login required"});
 let stage="authentication";
 try{
 const auth=await fetch(URL_BASE+"/auth/v1/user",{headers:{apikey:KEY,Authorization:"Bearer "+token}});
 if(!auth.ok)return send(401,{error:"Login required"});
 const user=await auth.json();
 if(!user.id||!allow.includes(String(user.email||"").toLowerCase()))return send(403,{error:"Access denied"});
 if(!process.env.PB_DIRECTORY_DATABASE_URL)return send(503,{error:"Private database adapter not configured"});
 stage="driver";
 const {Client}=require("pg");
 const ca=process.env.PB_DIRECTORY_DATABASE_CA;
 if(!ca)return send(503,{error:"Database CA certificate not configured"});
 const uri=new URL(process.env.PB_DIRECTORY_DATABASE_URL);
 for(const k of ["sslmode","sslcert","sslkey","sslrootcert","ssl"])uri.searchParams.delete(k);
 const db=new Client({connectionString:uri.toString(),ssl:{ca:ca.replace(/\\n/g,"\n"),rejectUnauthorized:true},connectionTimeoutMillis:5000,statement_timeout:5000});
 try{
 stage="connection";
 await db.connect();
 stage="query";
 const result=await db.query("select player_id,display_name,league,team_name,position,games_played,goals,assists,points,shots,points_per_game,source_season_id,retrieved_at from pb_intelligence.directory_rows where (display_name ilike $1 or team_name ilike $1) and ($2='' or league=$2) order by display_name,player_id limit 500",["%"+String(req.query?.q||"").slice(0,100)+"%",String(req.query?.league||"").slice(0,20).toLowerCase()]);
 return send(200,{rows:result.rows,limit:500});
 }finally{await db.end().catch(()=>{})}
 }catch(e){const code=String(e?.code||"UNKNOWN");const safe=/^[A-Z0-9_]{1,40}$/.test(code)?code:"UNKNOWN";console.error("Directory failure",stage,safe);return send(502,{error:"Directory temporarily unavailable ("+stage+": "+safe+")"})}
};
