/**
 * config.js
 * Deployed endpoints, in one place. The Worker serves the story API and review
 * queue (worker/index.js); R2 serves the PAD-US vector tiles.
 */

export const WORKER_URL = "https://land-map-upload.jonahdaxlessuk.workers.dev";
export const TILES_URL  = "https://pub-bdc2c7b1ac9a4433b370860680b9321f.r2.dev/pad-us-national.pmtiles";
