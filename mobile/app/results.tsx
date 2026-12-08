import { Ionicons } from '@expo/vector-icons';
import * as Clipboard from 'expo-clipboard';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, Share, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { submitFeedback } from '../src/api/client';
import type { FingerName, HandSide } from '../src/api/types';
import { AdjustSizesSheet } from '../src/components/AdjustSizesSheet';
import { OutlinedButton, PrimaryButton } from '../src/components/Buttons';
import { RelativeWidthBars } from '../src/components/RelativeWidthBars';
import { StepHeader } from '../src/components/StepHeader';
import { useSizingStore } from '../src/store/useSizingStore';
import { Colors, Fonts, Radii, Spacing, TouchTarget } from '../src/theme/tokens';
import {
  FINGER_LABELS,
  FINGER_ORDER,
  buildOrderShareSummary,
  collectAdjustmentDiffs,
  formatSizeLabel,
  formatWidthMm,
} from '../src/utils/sizing';

function MiniNailSwatch({ finger }: { finger: FingerName }) {
  const widthMap: Record<FingerName, number> = {
    thumb: 15,
    index: 12,
    middle: 13,
    ring: 12,
    little: 10,
  };
  const w = widthMap[finger];
  return (
    <View style={styles.miniNailWrap}>
      <View
        style={[
          styles.miniNail,
          {
            width: w,
            height: 17,
            borderTopLeftRadius: w * 0.45,
            borderTopRightRadius: w * 0.45,
            borderBottomLeftRadius: w * 0.35,
            borderBottomRightRadius: w * 0.35,
          },
        ]}
      />
    </View>
  );
}

export default function ResultsScreen() {
  const router = useRouter();
  const selectedHand = useSizingStore((s) => s.selectedHand);
  const captures = useSizingStore((s) => s.captures);
  const adjustments = useSizingStore((s) => s.adjustments);
  const setSelectedHand = useSizingStore((s) => s.setSelectedHand);
  const setPhotoType = useSizingStore((s) => s.setPhotoType);
  const setHandAdjustments = useSizingStore((s) => s.setHandAdjustments);
  const resetHand = useSizingStore((s) => s.resetHand);
  const getHandMeasurements = useSizingStore((s) => s.getHandMeasurements);
  const getLatestRequestId = useSizingStore((s) => s.getLatestRequestId);

  const [activeHand, setActiveHand] = useState<HandSide>(selectedHand);
  const [sheetVisible, setSheetVisible] = useState(false);
  const [copiedBanner, setCopiedBanner] = useState(false);

  const handMeasurements = getHandMeasurements(activeHand);
  const handAdjustments = adjustments[activeHand];
  const otherHand: HandSide = activeHand === 'left' ? 'right' : 'left';
  const otherHasData = Boolean(captures[otherHand].fingers || captures[otherHand].thumb);

  const hasBetweenSizes = FINGER_ORDER.some(
    (f) => handMeasurements[f]?.between_sizes && !handAdjustments[f],
  );
  const warnings = [
    ...(captures[activeHand].fingers?.warnings ?? []),
    ...(captures[activeHand].thumb?.warnings ?? []),
  ];

  const handleSwitchHand = () => {
    if (otherHasData) {
      setActiveHand(otherHand);
      setSelectedHand(otherHand);
      return;
    }
    setSelectedHand(otherHand);
    setPhotoType('fingers');
    router.push('/capture');
  };

  const handleSaveAdjustments = async (nextDraft: Partial<Record<FingerName, string>>) => {
    setHandAdjustments(activeHand, nextDraft);
    setSheetVisible(false);

    const reqId = getLatestRequestId(activeHand);
    const diffs = collectAdjustmentDiffs({
      hand: activeHand,
      measurements: handMeasurements,
      draftAdjustments: nextDraft,
    });
    if (reqId && diffs.length > 0) {
      try {
        await submitFeedback({ request_id: reqId, adjustments: diffs });
      } catch {
        // Non-blocking feedback submission; keep adjusted sizes in local store
      }
    }
  };

  const shareSummaryText = buildOrderShareSummary({
    left: getHandMeasurements('left'),
    right: getHandMeasurements('right'),
    leftAdjustments: adjustments.left,
    rightAdjustments: adjustments.right,
  });

  const handleShare = async () => {
    await Share.share({
      message: shareSummaryText,
      title: 'My Nang Size Detector Results',
    });
  };

  const handleCopy = async () => {
    await Clipboard.setStringAsync(shareSummaryText);
    setCopiedBanner(true);
    setTimeout(() => setCopiedBanner(false), 2500);
  };

  const handleMeasureAgain = () => {
    resetHand(activeHand);
    router.replace('/capture');
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <View style={styles.bgBlobTopRight} pointerEvents="none" />
      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <StepHeader step={3} onBack={() => router.back()} />

        <Text style={styles.title}>Your nail sizes</Text>
        <Text style={styles.subtitle}>
          We&apos;ve measured your nails. Here are your results.
        </Text>

        {/* Hand Summary Card */}
        <View style={styles.handSummaryCard}>
          <View style={styles.handBadge}>
            <Ionicons
              name={activeHand === 'left' ? 'hand-left-outline' : 'hand-right-outline'}
              size={22}
              color={Colors.primary}
            />
          </View>
          <View style={styles.handMeta}>
            <Text style={styles.handHeading}>
              {activeHand === 'left' ? 'Left' : 'Right'} Hand Measurement
            </Text>
            <Text style={styles.handSubtext}>Calibrated to Nepali Rs 5 note</Text>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={
              otherHasData ? `Switch to ${otherHand} hand` : `Measure ${otherHand} hand`
            }
            onPress={handleSwitchHand}
            style={styles.switchPill}
          >
            <Text style={styles.switchPillText}>
              {otherHasData ? 'Switch Hand' : `Add ${otherHand === 'left' ? 'Left' : 'Right'}`}
            </Text>
          </Pressable>
        </View>

        {/* Results Table + Visual Nails + Relative Width Bars */}
        <View style={styles.resultsCard}>
          <View style={styles.tableHeader}>
            <Text style={[styles.colHeader, styles.colFinger]}>Finger</Text>
            <Text style={[styles.colHeader, styles.colWidth]}>Width</Text>
            <Text style={[styles.colHeader, styles.colSize]}>Nail Size</Text>
          </View>

          {FINGER_ORDER.map((finger, idx) => {
            const item = handMeasurements[finger];
            const adjustedSize = handAdjustments[finger];
            const isBetween = Boolean(item?.between_sizes && !adjustedSize);
            const isOutOfRange = Boolean(
              item && (item.out_of_range !== null || item.size === null) && !adjustedSize,
            );
            const isAdjusted = Boolean(adjustedSize);
            const displaySize = item ? formatSizeLabel(item, adjustedSize) : '--';

            return (
              <View
                key={finger}
                style={[
                  styles.tableRow,
                  idx < FINGER_ORDER.length - 1 && styles.tableRowDivider,
                  isBetween && styles.tableRowHighlighted,
                  isOutOfRange && styles.tableRowError,
                ]}
              >
                <View style={styles.colFinger}>
                  <View style={styles.fingerTitleRow}>
                    <MiniNailSwatch finger={finger} />
                    <Text style={styles.fingerText}>{FINGER_LABELS[finger]}</Text>
                  </View>
                  {isAdjusted ? (
                    <Text style={styles.adjustedHint}>Adjusted</Text>
                  ) : item?.needs_review ? (
                    <Text style={styles.reviewHint}>Check fit</Text>
                  ) : null}
                </View>

                <Text style={[styles.colWidth, styles.widthMono]}>
                  {item ? formatWidthMm(item.width_mm) : '--'}
                </Text>

                <View style={styles.colSize}>
                  <View
                    style={[
                      styles.sizeBadge,
                      isBetween && styles.sizeBadgeWide,
                      isOutOfRange && styles.sizeBadgeError,
                    ]}
                  >
                    <Text
                      style={[
                        styles.sizeBadgeText,
                        isOutOfRange && styles.sizeBadgeErrorText,
                      ]}
                    >
                      {displaySize}
                    </Text>
                  </View>
                </View>
              </View>
            );
          })}

          {hasBetweenSizes ? (
            <View style={styles.betweenNote}>
              <Ionicons name="information-circle-outline" size={16} color={Colors.primary} />
              <Text style={styles.betweenNoteText}>
                Highlighted rows are between two sizes. The wider size is recommended first so it
                can be gently filed to fit.
              </Text>
            </View>
          ) : null}

          {warnings.length > 0 ? (
            <View style={styles.warningBox}>
              {warnings.map((w, idx) => (
                <Text key={`${w}-${idx}`} style={styles.warningText}>
                  {w}
                </Text>
              ))}
            </View>
          ) : null}

          <RelativeWidthBars measurements={handMeasurements} adjustments={handAdjustments} />
        </View>

        {/* Actions */}
        <View style={styles.actionsStack}>
          <PrimaryButton
            label="Share With My Order"
            leftIcon={<Ionicons name="share-outline" size={18} color={Colors.onPrimary} />}
            onPress={() => void handleShare()}
          />
          <OutlinedButton
            label="Adjust My Sizes"
            leftIcon={<Ionicons name="options-outline" size={18} color={Colors.textPrimary} />}
            onPress={() => setSheetVisible(true)}
          />
          <OutlinedButton
            label={copiedBanner ? 'Copied Order Summary!' : 'Copy Summary'}
            leftIcon={<Ionicons name="copy-outline" size={18} color={Colors.textPrimary} />}
            onPress={() => void handleCopy()}
          />
          <OutlinedButton
            label="Measure Again"
            leftIcon={<Ionicons name="refresh-outline" size={18} color={Colors.textPrimary} />}
            onPress={handleMeasureAgain}
          />
        </View>
      </ScrollView>

      <AdjustSizesSheet
        visible={sheetVisible}
        hand={activeHand}
        measurements={handMeasurements}
        currentAdjustments={handAdjustments}
        onClose={() => setSheetVisible(false)}
        onSave={(nextDraft) => void handleSaveAdjustments(nextDraft)}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: Colors.canvas,
  },
  bgBlobTopRight: {
    position: 'absolute',
    top: -40,
    right: -50,
    width: 170,
    height: 170,
    borderRadius: Radii.pill,
    backgroundColor: Colors.blushBlob,
    opacity: 0.65,
  },
  scrollContent: {
    paddingHorizontal: Spacing.xl,
    paddingBottom: Spacing.xxxl,
  },
  title: {
    fontFamily: Fonts.heading,
    fontSize: 30,
    lineHeight: 36,
    color: Colors.textPrimary,
    textAlign: 'center',
    marginBottom: Spacing.xs,
  },
  subtitle: {
    fontFamily: Fonts.body,
    fontSize: 13,
    lineHeight: 19,
    color: Colors.textSecondary,
    textAlign: 'center',
    marginBottom: Spacing.lg,
  },
  handSummaryCard: {
    backgroundColor: Colors.mistBlue,
    borderRadius: Radii.xl,
    padding: Spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.md,
    marginBottom: Spacing.md,
  },
  handBadge: {
    width: 44,
    height: 44,
    borderRadius: Radii.pill,
    backgroundColor: Colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  handMeta: {
    flex: 1,
  },
  handHeading: {
    fontFamily: Fonts.heading,
    fontSize: 17,
    color: Colors.textPrimary,
  },
  handSubtext: {
    fontFamily: Fonts.body,
    fontSize: 11,
    color: Colors.textSecondary,
  },
  switchPill: {
    minHeight: TouchTarget.minHeight,
    paddingHorizontal: Spacing.md,
    borderRadius: Radii.pill,
    borderWidth: 1,
    borderColor: Colors.border,
    backgroundColor: Colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  switchPillText: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 12,
    color: Colors.textPrimary,
  },
  resultsCard: {
    backgroundColor: Colors.surface,
    borderRadius: Radii.xl,
    borderWidth: 1,
    borderColor: Colors.border,
    padding: Spacing.lg,
    marginBottom: Spacing.xl,
  },
  tableHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingBottom: Spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: Colors.border,
  },
  colHeader: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 12,
    color: Colors.textSecondary,
  },
  colFinger: {
    flex: 1.3,
  },
  colWidth: {
    flex: 1,
    textAlign: 'center',
  },
  colSize: {
    flex: 0.9,
    alignItems: 'flex-end',
    textAlign: 'right',
  },
  tableRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: Spacing.sm,
    paddingHorizontal: Spacing.sm,
    borderRadius: Radii.pill,
    marginTop: 2,
  },
  tableRowDivider: {
    borderBottomWidth: 1,
    borderBottomColor: Colors.border,
  },
  tableRowHighlighted: {
    backgroundColor: Colors.mistBlue,
    borderBottomWidth: 0,
  },
  tableRowError: {
    backgroundColor: Colors.errorContainer,
    borderBottomWidth: 0,
  },
  fingerTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.sm,
  },
  miniNailWrap: {
    width: 18,
    alignItems: 'center',
    justifyContent: 'center',
  },
  miniNail: {
    backgroundColor: Colors.nailFill,
    borderWidth: 1,
    borderColor: Colors.nailStroke,
  },
  fingerText: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 14,
    color: Colors.textPrimary,
  },
  adjustedHint: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 10,
    color: Colors.primary,
    marginLeft: 26,
  },
  reviewHint: {
    fontFamily: Fonts.body,
    fontSize: 10,
    color: Colors.textSecondary,
    marginLeft: 26,
  },
  widthMono: {
    fontFamily: Fonts.mono,
    fontSize: 14,
    color: Colors.textPrimary,
  },
  sizeBadge: {
    minWidth: 34,
    height: 32,
    paddingHorizontal: Spacing.sm,
    borderRadius: Radii.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sizeBadgeWide: {
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.primary,
  },
  sizeBadgeError: {
    borderWidth: 1,
    borderColor: Colors.error,
    backgroundColor: Colors.surface,
  },
  sizeBadgeText: {
    fontFamily: Fonts.bodySemiBold,
    fontSize: 14,
    color: Colors.textPrimary,
  },
  sizeBadgeErrorText: {
    fontSize: 11,
    color: Colors.onErrorContainer,
  },
  betweenNote: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: Spacing.sm,
    backgroundColor: Colors.mistBlue,
    borderRadius: Radii.md,
    padding: Spacing.md,
    marginTop: Spacing.md,
  },
  betweenNoteText: {
    flex: 1,
    fontFamily: Fonts.body,
    fontSize: 12,
    lineHeight: 17,
    color: Colors.textPrimary,
  },
  warningBox: {
    marginTop: Spacing.sm,
    backgroundColor: Colors.errorContainer,
    borderRadius: Radii.md,
    padding: Spacing.md,
    gap: 4,
  },
  warningText: {
    fontFamily: Fonts.body,
    fontSize: 12,
    color: Colors.onErrorContainer,
  },
  actionsStack: {
    gap: Spacing.md,
  },
});
