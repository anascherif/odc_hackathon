/** API calls go to FastAPI (local, or the EC2 tunnel on the same port). */
const API_URL = process.env.API_URL || 'http://127.0.0.1:8000';

module.exports = {
  reactStrictMode: true,
  devIndicators: false,
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${API_URL}/api/:path*` }];
  },
};
