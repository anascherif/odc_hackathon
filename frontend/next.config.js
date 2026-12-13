/** API calls go to FastAPI (local, or the EC2 tunnel on the same port). */
const API_URL = process.env.API_URL || 'http://127.0.0.1:8000';

module.exports = {
  reactStrictMode: true,
  // NEXT_DIST_DIR lets a production build run next to the dev server without touching its .next folder
  distDir: process.env.NEXT_DIST_DIR || '.next',
  devIndicators: false,
  poweredByHeader: false,
  async headers() {
    return [{
      source: '/:path*',
      headers: [
        { key: 'X-Content-Type-Options', value: 'nosniff' },
        { key: 'X-Frame-Options', value: 'DENY' },
        { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
        { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
      ],
    }];
  },
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${API_URL}/api/:path*` }];
  },
};
