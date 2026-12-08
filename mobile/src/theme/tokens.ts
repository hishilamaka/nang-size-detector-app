/**
 * Design system tokens for Nang Size Detector.
 * All colors, typography, spacing, and radii live here — no hardcoded colors in components.
 */

export const Colors = {
  /** Canvas / app background: Warm Blush Ivory */
  canvas: '#FDF9F7',
  /** Elevated cards (instructions, results): Pure White */
  surface: '#FFFFFF',
  /** Primary actions, active step indicators, active toggles: Dusty Mauve */
  primary: '#8E5D66',
  /** Text on primary Dusty Mauve (WCAG AA compliant with white text) */
  onPrimary: '#FFFFFF',
  /** Fills, nail icons, decorative accents (too light for white text): Soft Rose */
  dustyBlue: '#C89BA2',
  /** Soft nail fill highlight for illustrations & nail preview shapes */
  nailFill: '#F2C6C2',
  /** Darker nail rim / subtle accent stroke */
  nailStroke: '#D9A29D',
  /** Privacy notices, between-size row highlight, segmented track: Soft Rose Blush */
  mistBlue: '#F8EAE8',
  /** Subtle decorative background blush blob */
  blushBlob: '#F5E4E1',
  /** Calibration-success & Ready chips: Soft Sage */
  softSage: '#E3EDE3',
  /** Dark ink inside Soft Sage badge */
  onSoftSage: '#244A2C',
  /** Primary text: Warm Deep Espresso */
  textPrimary: '#2C2123',
  /** Secondary text: Muted Cocoa */
  textSecondary: '#6B5B5E',
  /** Subtle border & inactive progress track */
  border: '#EADAD8',
  /** Disabled button background */
  disabledBg: '#E9DCD9',
  /** Disabled button text (WCAG AA on disabledBg) */
  disabledText: '#5F5053',
  /** Translucent dark pill on camera viewfinder */
  overlayPillBg: 'rgba(44, 33, 35, 0.84)',
  /** Subtle translucent fill inside camera guide shapes */
  guideFill: 'rgba(255, 255, 255, 0.08)',
  /** Error color */
  error: '#B33A3A',
  /** Soft error container background */
  errorContainer: '#FDECEC',
  /** High-contrast text inside errorContainer */
  onErrorContainer: '#7F1D1D',
} as const;

export const Fonts = {
  heading: 'PlayfairDisplay_600SemiBold',
  body: 'Poppins_400Regular',
  bodyMedium: 'Poppins_500Medium',
  bodySemiBold: 'Poppins_600SemiBold',
  mono: 'SourceCodePro_600SemiBold',
} as const;

export const Spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
} as const;

export const Radii = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  pill: 999,
} as const;

export const TouchTarget = {
  minHeight: 44,
  minWidth: 44,
} as const;
