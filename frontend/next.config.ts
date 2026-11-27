import type { NextConfig } from 'next';

const backend = process.env.BACKEND_URL || 'http://127.0.0.1:8000';
const config: NextConfig = {
  experimental: { proxyClientMaxBodySize: '52mb' },
  async rewrites() {
    return { beforeFiles: ['/api/:path*', '/auth/:path*', '/sample-workbook', '/jobs/:id/report'].map(source => ({ source, destination: `${backend}${source}` })), afterFiles: [], fallback: [] };
  },
  async headers() {
    return [{ source: '/:path*', headers: [
      { key: 'X-Content-Type-Options', value: 'nosniff' },
      { key: 'X-Frame-Options', value: 'DENY' },
      { key: 'Referrer-Policy', value: 'same-origin' },
      { key: 'Cache-Control', value: 'no-store' },
    ] }];
  },
};
export default config;
