import { readPilot } from './handler.mjs';
// Default is disabled. Bind only an ephemeral worker's PUBLIC key and UTC expiry.
const config = {publicKey:"",expires:0,prefix:""};
Deno.serve((req:Request) => readPilot(req, config, (name:string) => {
  const origin = Deno.env.get('SUPABASE_URL');
  const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
  if (!origin || !key) throw Error('Missing storage configuration');
  return fetch(origin+'/storage/v1/object/authenticated/scouting-videos/'+name,{
    headers:{Authorization:'Bearer '+key,apikey:key}, redirect:'error'
  });
}));
