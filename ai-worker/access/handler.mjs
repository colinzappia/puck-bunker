// Private pilot only. Worker signatures cover the clip, endpoint and time.
// The caller cannot choose a bucket, filename, URL or upstream headers.
export const audience = 'pb-pilot-reader/v1';
const headers = {'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'};
const deny = (status=403) => new Response(null,{status,headers});
const bytes = value => Uint8Array.from(atob(value), c => c.charCodeAt(0));

export async function readPilot(req, config, download) {
  if (req.method !== 'POST') return deny(405);
  const now = Math.floor(Date.now()/1000);
  if (!/^[A-Za-z0-9_]{1,80}_$/.test(config.prefix ?? '') || !config.publicKey || !Number.isSafeInteger(config.expires) ||
      config.expires <= now || config.expires > now + 900) return deny();
  const clip = req.headers.get('x-clip') ?? '';
  const time = req.headers.get('x-time') ?? '';
  const signature = req.headers.get('x-signature') ?? '';
  if (!/^(00[1-9]|01[01])$/.test(clip) || !/^\d{10}$/.test(time) ||
      Math.abs(now - Number(time)) > 30 || signature.length !== 88) return deny();
  try {
    const key = await crypto.subtle.importKey('raw',bytes(config.publicKey),'Ed25519',false,['verify']);
    const message = new TextEncoder().encode([audience,clip,time].join('\n'));
    if (!(await crypto.subtle.verify('Ed25519',key,bytes(signature),message))) return deny();
  } catch { return deny(); }
  try {
    const object = await download(config.prefix + clip + '.mp4');
    if (object.status !== 200 || !object.body) return deny(502);
    return new Response(object.body,{headers:{...headers,'Content-Type':'video/mp4'}});
  } catch { return deny(502); }
}
