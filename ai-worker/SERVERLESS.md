# Admin short clip pilot

The review page uses the authenticated studio-analyze API. Keep STUDIO_SERVERLESS unset until a metered test is approved. Set RUNPOD_ENDPOINT_ID and a sensitive server-only RUNPOD_API_KEY scoped to job requests. Enable with STUDIO_SERVERLESS=1 and redeploy. Disable by removing the switch and redeploying. Cancel outstanding jobs separately. Key rotation invalidates signed polling handles.

Use a queue endpoint with zero minimum workers and one maximum. The tested bootstrap revision is 7629140. A cold start can take longer than the clip. The UI accepts short MP4 clips up to 3 MB and 30 seconds for white jerseys. Payloads travel inline to Runpod. This route has no persistent game storage. Review identity before approving observations.

Run node tests/serverless.cjs and node tests/studio-report.cjs locally. Browser regression uses python tests/ai-scouting.py PERIOD_MP4 SHORT_MP4 RESULT_JSON with private local fixtures and mocked network responses. A real signed-in submission, polling and download must still be tested following credential setup. Compare identity against independent annotations before making accuracy claims.
