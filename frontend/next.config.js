/**
 * The UI runs on a laptop; the API runs on EC2 and is reached through the SSH tunnel
 * (`ssh -L 8000:localhost:8000 odc-hackathon`). Every /api/* call is rewritten to it,
 * so the browser sees a single origin.
 */
const API_URL = process.env.API_URL || 'http://localhost:8000'

/** @type {import('next').NextConfig} */
module.exports = {
  reactStrictMode: true,
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${API_URL}/api/:path*` }]
  },
}
