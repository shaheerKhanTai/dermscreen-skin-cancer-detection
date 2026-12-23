import { Router } from 'express';
import { z } from 'zod';
import { asyncHandler } from '../middleware/error.js';
import { requireAuth } from '../middleware/auth.js';
import { singleImage } from '../middleware/upload.js';
import { badRequest, notFound } from '../utils/errors.js';
import * as predictionService from '../services/predictionService.js';

const router = Router();

router.post(
  '/',
  requireAuth,
  singleImage,
  asyncHandler(async (req, res) => {
    if (!req.file) throw badRequest('No image uploaded (field name must be "image")');
    const explain = req.body?.explain !== 'false';
    const result = await predictionService.createPrediction({
      userId: req.user.id,
      buffer: req.file.buffer,
      filename: req.file.originalname,
      mimetype: req.file.mimetype,
      explain,
    });
    res.status(201).json(result);
  })
);

router.get(
  '/history',
  requireAuth,
  asyncHandler(async (req, res) => {
    const limit = Math.min(Number(req.query.limit || 20), 100);
    const offset = Math.max(Number(req.query.offset || 0), 0);
    const result = await predictionService.listPredictions({
      userId: req.user.id,
      limit,
      offset,
    });
    res.json(result);
  })
);

router.get(
  '/stats',
  requireAuth,
  asyncHandler(async (req, res) => {
    res.json(await predictionService.userStats({ userId: req.user.id }));
  })
);

router.get(
  '/:id',
  requireAuth,
  asyncHandler(async (req, res) => {
    const id = z.string().uuid().parse(req.params.id);
    const row = await predictionService.getPredictionById({ id, userId: req.user.id });
    if (!row) throw notFound('Prediction not found');
    res.json(row);
  })
);

export default router;
