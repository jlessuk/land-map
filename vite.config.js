import { resolve } from "path";
import { defineConfig } from "vite";

// Two-page app: the public map (index.html) and the auth-gated review
// queue (review.html). review.html deliberately doesn't import maplibre-gl
// / pmtiles, so it stays a tiny, fast-loading page on its own.
export default defineConfig({
  build: {
    rollupOptions: {
      input: {
        main:   resolve(__dirname, "index.html"),
        review: resolve(__dirname, "review.html"),
      },
    },
  },
});
