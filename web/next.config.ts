import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  ...(process.env.LEDGER_EXPORT==="1"
    ? {output:"export" as const}
    : {cacheComponents:true,partialPrefetching:true}),
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
