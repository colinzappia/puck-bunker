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
 try{
 const auth=await fetch(URL_BASE+"/auth/v1/user",{headers:{apikey:KEY,Authorization:"Bearer "+token}});
 if(!auth.ok)return send(401,{error:"Login required"});
 const user=await auth.json();
 if(!user.id||!allow.includes(String(user.email||"").toLowerCase()))return send(403,{error:"Access denied"});
 // A server-side database adapter must be configured before live access.
 // Do not expose the private schema through PostgREST or grant browser access.
 return send(503,{error:"Private database adapter not configured"});
 }catch{return send(502,{error:"Directory temporarily unavailable"})}
};
