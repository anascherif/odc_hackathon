# Frontend (Next.js)

Runs on a laptop. The API runs on the EC2 workspace and is reached through the SSH tunnel.

```sh
# terminal 1, keep open: forward the API port
ssh -N -L 8000:localhost:8000 odc-hackathon

# terminal 2
cd frontend
npm install
npm run dev            # http://localhost:3000
```

`/api/*` is rewritten to `http://localhost:8000` (set `API_URL` to change it). If the tunnel is down,
every screen shows "The API cannot be reached" with a Retry button.
