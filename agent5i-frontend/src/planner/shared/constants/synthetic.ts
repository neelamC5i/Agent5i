/**
 * Synthetic node IDs shared with the backend synthesizer
 * (see backend/services/upload_pipeline/synthesizer.py).
 *
 * Collision-proof tokens chosen so a real user node named "start" or "end"
 * never clashes with our visual scaffolding.
 */
export const SYNTHETIC_START_ID = '__synthetic_start__';
export const SYNTHETIC_END_ID = '__synthetic_end__';
