import { StyleSheet, Text, View } from 'react-native';
import type { FingerMeasurement, FingerName } from '../api/types';
import { Colors, Fonts, Radii, Spacing } from '../theme/tokens';
import { FINGER_LABELS, FINGER_ORDER, formatSizeLabel, formatWidthMm } from '../utils/sizing';

interface RelativeWidthBarsProps {
  measurements: Partial<Record<FingerName, FingerMeasurement>>;
  adjustments?: Partial<Record<FingerName, string>>;
}

const NAIL_HEIGHTS: Record<FingerName, number> = {
  thumb: 46,
  index: 40,
  middle: 42,
  ring: 38,
  little: 32,
};

export function RelativeWidthBars({ measurements, adjustments = {} }: RelativeWidthBarsProps) {
  const widths = FINGER_ORDER.map((f) => measurements[f]?.width_mm ?? 0);
  const maxWidth = Math.max(15.0, ...widths);

  return (
    <View style={styles.container}>
      {/* Visual nail-size preview strip */}
      <View style={styles.nailPreviewRow}>
        {FINGER_ORDER.map((finger) => {
          const item = measurements[finger];
          const adjustedSize = adjustments[finger];
          const sizeLabel = item ? formatSizeLabel(item, adjustedSize) : '--';
          const widthMm = item?.width_mm ?? 9.5;
          const nailW = Math.max(16, Math.min(30, Math.round((widthMm / maxWidth) * 30)));
          const nailH = NAIL_HEIGHTS[finger];

          return (
            <View key={`preview-${finger}`} style={styles.nailPreviewCol}>
              <View style={styles.nailBox}>
                <View
                  style={[
                    styles.nailShape,
                    {
                      width: nailW,
                      height: nailH,
                      borderTopLeftRadius: nailW * 0.45,
                      borderTopRightRadius: nailW * 0.45,
                      borderBottomLeftRadius: nailW * 0.35,
                      borderBottomRightRadius: nailW * 0.35,
                    },
                  ]}
                >
                  <View style={styles.nailHighlight} />
                </View>
              </View>
              <Text style={styles.nailSizeCaption} numberOfLines={1}>
                {sizeLabel}
              </Text>
            </View>
          );
        })}
      </View>

      <View style={styles.barsSection}>
        <View style={styles.headerRow}>
          <Text style={styles.sectionTitle}>Relative Nail Widths</Text>
          <Text style={styles.scaleLabel}>mm scale</Text>
        </View>

        {FINGER_ORDER.map((finger, idx) => {
          const item = measurements[finger];
          const widthMm = item?.width_mm ?? 0;
          const pct = item ? Math.max(8, Math.min(100, (widthMm / maxWidth) * 100)) : 0;
          const barColor = idx === FINGER_ORDER.length - 1 ? Colors.primary : Colors.dustyBlue;

          return (
            <View key={finger} style={styles.barRow}>
              <Text style={styles.fingerName}>{FINGER_LABELS[finger]}</Text>
              <View style={styles.track}>
                {item ? (
                  <View style={[styles.fill, { width: `${pct}%`, backgroundColor: barColor }]} />
                ) : null}
              </View>
              <Text style={styles.mmValue}>{item ? formatWidthMm(widthMm) : '--'}</Text>
            </View>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    paddingTop: Spacing.lg,
    gap: Spacing.lg,
  },
  nailPreviewRow: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-around',
    paddingVertical: Spacing.sm,
  },
  nailPreviewCol: {
    alignItems: 'center',
    gap: Spacing.xs,
    flex: 1,
  },
  nailBox: {
    height: 48,
    justifyContent: 'flex-end',
    alignItems: 'center',
  },
  nailShape: {
    backgroundColor: Colors.nailFill,
    borderWidth: 1,
    borderColor: Colors.nailStroke,
    overflow: 'hidden',
    alignItems: 'center',
    paddingTop: 4,
  },
  nailHighlight: {
    width: '55%',
    height: '32%',
    borderRadius: Radii.pill,
    backgroundColor: Colors.surface,
    opacity: 0.45,
  },
  nailSizeCaption: {
    fontFamily: Fonts.bodySemiBold,
    fontSize: 12,
    color: Colors.textPrimary,
  },
  barsSection: {
    paddingTop: Spacing.md,
    borderTopWidth: 1,
    borderTopColor: Colors.border,
    gap: Spacing.sm,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: Spacing.xs,
  },
  sectionTitle: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 12,
    color: Colors.textSecondary,
  },
  scaleLabel: {
    fontFamily: Fonts.mono,
    fontSize: 11,
    color: Colors.textSecondary,
  },
  barRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.sm,
  },
  fingerName: {
    width: 56,
    fontFamily: Fonts.body,
    fontSize: 12,
    color: Colors.textPrimary,
  },
  track: {
    flex: 1,
    height: 8,
    borderRadius: Radii.pill,
    backgroundColor: Colors.mistBlue,
    overflow: 'hidden',
  },
  fill: {
    height: '100%',
    borderRadius: Radii.pill,
  },
  mmValue: {
    width: 68,
    textAlign: 'right',
    fontFamily: Fonts.mono,
    fontSize: 12,
    color: Colors.textPrimary,
  },
});
