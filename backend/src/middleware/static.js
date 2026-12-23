import express from 'express';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
// __dirname is backend/src/middleware → up two levels to backend/, then public/
export const PUBLIC_DIR = path.join(__dirname, '..', '..', 'public');

/** Serve the static Tailwind/vanilla-JS frontend. */
const staticFrontend = express.static(PUBLIC_DIR, {
  extensions: ['html'],
  maxAge: 0,
});

export default staticFrontend;
