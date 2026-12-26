// Read-only deployment diagnostic. Never enqueue work or log provider payloads.
async function check() {
  if (process.env.VERCEL_ENV !== 'production') return;
  const { RUNPOD_ENDPOINT_ID: id, RUNPOD_API_KEY: key } = process.env;
  if (!key || !/^[a-z0-9]{8,32}$/.test(id || '')) {
    console.warn('Studio worker check skipped (configuration incomplete)');
    return;
  }
  const response = await fetch('https://api.runpod.ai/v2/' + id + '/health', {
    headers: { Authorization: 'Bearer ' + key },
    redirect: 'error',
    signal: AbortSignal.timeout(8000)
  });
  const data = response.ok && await response.json();
  console.log('Studio worker check', response.status,
    data.jobs && data.workers ? 'health verified' : 'health unavailable');
}
check().catch(() => console.warn('Studio worker check unavailable'));
