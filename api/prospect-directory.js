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
 const ca="-----BEGIN CERTIFICATE-----\nMIIDxDCCAqygAwIBAgIUbLxMod62P2ktCiAkxnKJwtE9VPYwDQYJKoZIhvcNAQEL\nBQAwazELMAkGA1UEBhMCVVMxEDAOBgNVBAgMB0RlbHdhcmUxEzARBgNVBAcMCk5l\ndyBDYXN0bGUxFTATBgNVBAoMDFN1cGFiYXNlIEluYzEeMBwGA1UEAwwVU3VwYWJh\nc2UgUm9vdCAyMDIxIENBMB4XDTIxMDQyODEwNTY1M1oXDTMxMDQyNjEwNTY1M1ow\nazELMAkGA1UEBhMCVVMxEDAOBgNVBAgMB0RlbHdhcmUxEzARBgNVBAcMCk5ldyBD\nYXN0bGUxFTATBgNVBAoMDFN1cGFiYXNlIEluYzEeMBwGA1UEAwwVU3VwYWJhc2Ug\nUm9vdCAyMDIxIENBMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAqQXW\nQyHOB+qR2GJobCq/CBmQ40G0oDmCC3mzVnn8sv4XNeWtE5XcEL0uVih7Jo4Dkx1Q\nDmGHBH1zDfgs2qXiLb6xpw/CKQPypZW1JssOTMIfQppNQ87K75Ya0p25Y3ePS2t2\nGtvHxNjUV6kjOZjEn2yWEcBdpOVCUYBVFBNMB4YBHkNRDa/+S4uywAoaTWnCJLUi\ncvTlHmMw6xSQQn1UfRQHk50DMCEJ7Cy1RxrZJrkXXRP3LqQL2ijJ6F4yMfh+Gyb4\nO4XajoVj/+R4GwywKYrrS8PrSNtwxr5StlQO8zIQUSMiq26wM8mgELFlS/32Uclt\nNaQ1xBRizkzpZct9DwIDAQABo2AwXjALBgNVHQ8EBAMCAQYwHQYDVR0OBBYEFKjX\nuXY32CztkhImng4yJNUtaUYsMB8GA1UdIwQYMBaAFKjXuXY32CztkhImng4yJNUt\naUYsMA8GA1UdEwEB/wQFMAMBAf8wDQYJKoZIhvcNAQELBQADggEBAB8spzNn+4VU\ntVxbdMaX+39Z50sc7uATmus16jmmHjhIHz+l/9GlJ5KqAMOx26mPZgfzG7oneL2b\nVW+WgYUkTT3XEPFWnTp2RJwQao8/tYPXWEJDc0WVQHrpmnWOFKU/d3MqBgBm5y+6\njB81TU/RG2rVerPDWP+1MMcNNy0491CTL5XQZ7JfDJJ9CCmXSdtTl4uUQnSuv/Qx\nCea13BX2ZgJc7Au30vihLhub52De4P/4gonKsNHYdbWjg7OWKwNv/zitGDVDB9Y2\nCMTyZKG3XEu5Ghl1LEnI3QmEKsqaCLv12BnVjbkSeZsMnevJPs1Ye6TjjJwdik5P\no/bKiIz+Fq8=\n-----END CERTIFICATE-----";
 if(!ca)return send(503,{error:"Database CA certificate not configured"});
 const uri=new URL(process.env.PB_DIRECTORY_DATABASE_URL);
 for(const k of ["sslmode","sslcert","sslkey","sslrootcert","ssl"])uri.searchParams.delete(k);
 const db=new Client({connectionString:uri.toString(),ssl:{ca:ca.replace(/\\n/g,"\n"),rejectUnauthorized:true},connectionTimeoutMillis:5000,statement_timeout:5000});
 try{
 stage="connection";
 await db.connect();
 stage="query";
 const result=await db.query("select source,player_id,display_name,league,team_name,position,games_played,goals,assists,points,shots,points_per_game,source_season_id,retrieved_at from pb_intelligence.directory_rows where birthdate between '2008-09-16' and '2009-09-15' and (display_name ilike $1 or team_name ilike $1) and ($2='' or league=$2) order by display_name,player_id,league,source_season_id,team_name,position limit 501 offset $3",["%"+String(req.query?.q||"").slice(0,100)+"%",String(req.query?.league||"").slice(0,20).toLowerCase(),Math.min(1000000,Math.max(0,Math.floor(Number(req.query?.offset)||0)))]);
 return send(200,{rows:result.rows.slice(0,500),limit:500,hasMore:result.rows.length>500});
 }finally{await db.end().catch(()=>{})}
 }catch(e){const code=String(e?.code||"UNKNOWN");const safe=/^[A-Z0-9_]{1,40}$/.test(code)?code:"UNKNOWN";console.error("Directory failure",stage,safe);return send(502,{error:"Directory temporarily unavailable ("+stage+": "+safe+")"})}
};
