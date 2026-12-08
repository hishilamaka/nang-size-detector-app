import type {
  FingerMeasurement,
  FingerName,
  HandSide,
  MeasureSuccessResponse,
  SizeAdjustment,
} from '../api/types';

export const FINGER_ORDER: FingerName[] = ['thumb', 'index', 'middle', 'ring', 'little'];

export const FINGER_LABELS: Record<FingerName, string> = {
  thumb: 'Thumb',
  index: 'Index',
  middle: 'Middle',
  ring: 'Ring',
  little: 'Little',
};

export const SIZE_LABELS: readonly string[] = [
  '0',
  '1',
  '2',
  '3',
  '4',
  '5',
  '6',
  '7',
  '8',
  '9',
  '10',
  '11',
];

export const CONSENT_TEXT_VERSION = '2026-12-v1';

export function formatWidthMm(widthMm: number): string {
  return `${widthMm.toFixed(1)} mm`;
}

export function formatSizeLabel(
  measurement: FingerMeasurement,
  adjustedSize?: string | null,
): string {
  if (adjustedSize !== undefined && adjustedSize !== null) {
    return adjustedSize;
  }
  if (measurement.out_of_range !== null || measurement.size === null) {
    return 'Contact us';
  }
  if (measurement.between_sizes && measurement.alt_size !== null) {
    return `${measurement.size}/${measurement.alt_size}`;
  }
  return measurement.size;
}

export function stepSizeLabel(currentSize: string, direction: 'wider' | 'narrower'): string {
  const idx = SIZE_LABELS.indexOf(currentSize);
  if (idx === -1) {
    return '5';
  }
  if (direction === 'wider') {
    return SIZE_LABELS[Math.max(0, idx - 1)];
  }
  return SIZE_LABELS[Math.min(SIZE_LABELS.length - 1, idx + 1)];
}

export function mergeHandMeasurements(
  fingersResp?: MeasureSuccessResponse,
  thumbResp?: MeasureSuccessResponse,
): Partial<Record<FingerName, FingerMeasurement>> {
  const out: Partial<Record<FingerName, FingerMeasurement>> = {};
  if (thumbResp) {
    for (const item of thumbResp.fingers) {
      out[item.finger] = item;
    }
  }
  if (fingersResp) {
    for (const item of fingersResp.fingers) {
      out[item.finger] = item;
    }
  }
  return out;
}

function formatHandSummary(
  handLabel: string,
  handData: Partial<Record<FingerName, FingerMeasurement>>,
  adjustments: Partial<Record<FingerName, string>>,
): string | null {
  const parts: string[] = [];
  for (const finger of FINGER_ORDER) {
    const item = handData[finger];
    if (!item) {
      continue;
    }
    const label = formatSizeLabel(item, adjustments[finger]);
    parts.push(`${finger} ${label}`);
  }
  if (parts.length === 0) {
    return null;
  }
  return `${handLabel}: ${parts.join(', ')}.`;
}

export function buildOrderShareSummary(params: {
  left: Partial<Record<FingerName, FingerMeasurement>>;
  right: Partial<Record<FingerName, FingerMeasurement>>;
  leftAdjustments: Partial<Record<FingerName, string>>;
  rightAdjustments: Partial<Record<FingerName, string>>;
}): string {
  const segments: string[] = [];
  const leftLine = formatHandSummary('Left hand', params.left, params.leftAdjustments);
  const rightLine = formatHandSummary('Right hand', params.right, params.rightAdjustments);
  if (leftLine) {
    segments.push(leftLine);
  }
  if (rightLine) {
    segments.push(rightLine);
  }
  segments.push('Measured with Nang Size Detector.');
  return segments.join(' ');
}

export function collectAdjustmentDiffs(params: {
  hand: HandSide;
  measurements: Partial<Record<FingerName, FingerMeasurement>>;
  draftAdjustments: Partial<Record<FingerName, string>>;
}): SizeAdjustment[] {
  const diffs: SizeAdjustment[] = [];
  for (const finger of FINGER_ORDER) {
    const item = params.measurements[finger];
    const nextSize = params.draftAdjustments[finger];
    if (!item || nextSize === undefined) {
      continue;
    }
    const orig = item.size ?? item.alt_size ?? '';
    if (orig && nextSize !== orig) {
      diffs.push({
        finger,
        hand: params.hand,
        from: orig,
        to: nextSize,
      });
    }
  }
  return diffs;
}
