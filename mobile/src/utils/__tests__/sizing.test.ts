import assert from 'node:assert/strict';
import test from 'node:test';
import type { FingerMeasurement, FingerName } from '../../api/types';
import {
  buildOrderShareSummary,
  collectAdjustmentDiffs,
  formatSizeLabel,
  formatWidthMm,
  stepSizeLabel,
} from '../sizing.ts';

function makeMeasurement(
  finger: FingerName,
  widthMm: number,
  size: string | null,
  opts: Partial<FingerMeasurement> = {},
): FingerMeasurement {
  return {
    finger,
    raw_width_mm: widthMm,
    width_mm: widthMm,
    size,
    alt_size: null,
    between_sizes: false,
    out_of_range: null,
    confidence: 0.9,
    needs_review: false,
    ...opts,
  };
}

test('formatSizeLabel handles size 0, between_sizes, out_of_range, and adjustments', () => {
  const zero = makeMeasurement('thumb', 13.0, '0');
  assert.equal(formatSizeLabel(zero), '0');

  const between = makeMeasurement('little', 7.5, '8', {
    alt_size: '9',
    between_sizes: true,
  });
  assert.equal(formatSizeLabel(between), '8/9');
  assert.equal(formatSizeLabel(between, '9'), '9');

  const oor = makeMeasurement('thumb', 14.0, null, {
    alt_size: '0',
    out_of_range: 'above_largest',
  });
  assert.equal(formatSizeLabel(oor), 'Contact us');
});

test('formatWidthMm always renders one decimal place', () => {
  assert.equal(formatWidthMm(12.1), '12.1 mm');
  assert.equal(formatWidthMm(10), '10.0 mm');
});

test('buildOrderShareSummary formats both hands consistently with Section 4', () => {
  const left = {
    thumb: makeMeasurement('thumb', 12.1, '1'),
    index: makeMeasurement('index', 10.2, '4'),
    middle: makeMeasurement('middle', 11.0, '3'),
    ring: makeMeasurement('ring', 9.5, '5'),
    little: makeMeasurement('little', 7.5, '8', { alt_size: '9', between_sizes: true }),
  };
  const right = {
    thumb: makeMeasurement('thumb', 12.0, '1'),
    index: makeMeasurement('index', 10.0, '4'),
    middle: makeMeasurement('middle', 11.0, '3'),
    ring: makeMeasurement('ring', 9.5, '5'),
    little: makeMeasurement('little', 7.0, '9'),
  };

  const summary = buildOrderShareSummary({
    left,
    right,
    leftAdjustments: {},
    rightAdjustments: { ring: '6' },
  });

  assert.equal(
    summary,
    'Left hand: thumb 1, index 4, middle 3, ring 5, little 8/9. ' +
      'Right hand: thumb 1, index 4, middle 3, ring 6, little 9. ' +
      'Measured with Nang Size Detector.',
  );
});

test('stepSizeLabel steps cleanly from 0 to 11', () => {
  assert.equal(stepSizeLabel('0', 'wider'), '0');
  assert.equal(stepSizeLabel('0', 'narrower'), '1');
  assert.equal(stepSizeLabel('11', 'narrower'), '11');
  assert.equal(stepSizeLabel('8', 'wider'), '7');
});

test('collectAdjustmentDiffs emits only modified fingers', () => {
  const left = {
    thumb: makeMeasurement('thumb', 12.1, '1'),
    index: makeMeasurement('index', 10.2, '4'),
  };
  const diffs = collectAdjustmentDiffs({
    hand: 'left',
    measurements: left,
    draftAdjustments: { thumb: '1', index: '5' },
  });
  assert.deepEqual(diffs, [{ finger: 'index', hand: 'left', from: '4', to: '5' }]);
});
