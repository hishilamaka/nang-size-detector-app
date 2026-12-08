export type HandSide = 'left' | 'right';
export type PhotoType = 'fingers' | 'thumb';
export type FingerName = 'thumb' | 'index' | 'middle' | 'ring' | 'little';
export type OutOfRangeDirection = 'above_largest' | 'below_smallest';

export type RetakeReasonCode =
  | 'NOTE_NOT_FOUND'
  | 'NOTE_PARTIAL'
  | 'NOTE_DISTORTED'
  | 'HAND_NOT_FOUND'
  | 'FINGERS_MISSING'
  | 'IMAGE_BLURRY'
  | 'TOO_DARK'
  | 'TOO_BRIGHT'
  | 'GLARE';

export interface HealthResponse {
  status: 'ok';
  version: string;
}

export interface SizeChartEntry {
  label: string;
  width_mm: number;
}

export interface SizeChartResponse {
  sizes: SizeChartEntry[];
  between_rule: {
    formula: string;
    max_margin_mm: number;
    step_fraction: number;
    out_of_range_margin_mm: number;
    tie_breaker: string;
    between_sizes_recommendation: string;
  };
}

export interface FingerMeasurement {
  finger: FingerName;
  raw_width_mm: number;
  width_mm: number;
  size: string | null;
  alt_size: string | null;
  between_sizes: boolean;
  out_of_range: OutOfRangeDirection | null;
  confidence: number;
  needs_review: boolean;
}

export interface QualityMetrics {
  blur_score: number;
  brightness: number;
  glare_pct: number;
  note_visible: boolean;
  hand_detected: boolean;
}

export interface MeasureSuccessResponse {
  status: 'ok';
  request_id: string;
  hand: HandSide;
  photo_type: PhotoType;
  scale: {
    px_per_mm: number;
    note_aspect_error_pct: number;
  };
  fingers: FingerMeasurement[];
  quality: QualityMetrics;
  warnings: string[];
  message: string;
}

export interface MeasureRetakeResponse {
  status: 'retake';
  request_id: string;
  reason_code: RetakeReasonCode;
  message: string;
}

export type MeasureResponse = MeasureSuccessResponse | MeasureRetakeResponse;

export interface SizeAdjustment {
  finger: FingerName;
  hand: HandSide;
  from: string;
  to: string;
}

export interface FeedbackRequest {
  request_id: string;
  adjustments: SizeAdjustment[];
}
