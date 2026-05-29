/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",

  // Proxy /frigate/* → http://frigate:5000/* (Docker internal network)
  // Handles both HTTP (HLS) and WebSocket (MSE) — Next.js standalone proxies WS too.
  async rewrites() {
    const frigateInternal = process.env.FRIGATE_INTERNAL_URL ?? "http://frigate:5000";
    return [
      {
        source: "/frigate/:path*",
        destination: `${frigateInternal}/:path*`,
      },
    ];
  },

  images: {
    remotePatterns: [
      { protocol: "http", hostname: "localhost", port: "3000" },
      { protocol: "http", hostname: "frigate", port: "5000" },
    ],
  },
};

export default nextConfig;
