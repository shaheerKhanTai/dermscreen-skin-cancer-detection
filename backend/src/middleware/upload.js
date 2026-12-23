import multer from 'multer';
import { config } from '../config.js';

// Memory storage: we forward bytes to the ML service and never persist images.
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: config.upload.maxBytes, files: 1 },
  fileFilter: (_req, file, cb) => {
    // First-pass MIME gate. The ML service re-validates by decoding the bytes.
    if (!file.mimetype.startsWith('image/')) {
      return cb(new Error('Only image uploads are allowed'));
    }
    cb(null, true);
  },
});

export const singleImage = upload.single('image');
