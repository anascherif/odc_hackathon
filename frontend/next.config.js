/** API calls go to FastAPI (local, or the EC2 tunnel on the same port). */
const API_URL = process.env.API_URL || 'http://127.0.0.1:8000';

module.exports = {
  reactStrictMode: true,
  // NEXT_DIST_DIR lets a production build run next to the dev server without touching its .next folder
  distDir: process.env.NEXT_DIST_DIR || '.next',
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${API_URL}/api/:path*` }];
  },
};
