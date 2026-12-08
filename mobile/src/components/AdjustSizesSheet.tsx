import { Ionicons } from '@expo/vector-icons';
import { useEffect, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { FingerMeasurement, FingerName, HandSide } from '../api/types';
import { Colors, Fonts, Radii, Spacing, TouchTarget } from '../theme/tokens';
import { FINGER_LABELS, FINGER_ORDER, stepSizeLabel } from '../utils/sizing';
import { OutlinedButton, PrimaryButton } from './Buttons';

interface AdjustSizesSheetProps {
  visible: boolean;
  hand: HandSide;
  measurements: Partial<Record<FingerName, FingerMeasurement>>;
  currentAdjustments: Partial<Record<FingerName, string>>;
  onClose: () => void;
  onSave: (nextAdjustments: Partial<Record<FingerName, string>>) => void;
}

export function AdjustSizesSheet({
  visible,
  hand,
  measurements,
  currentAdjustments,
  onClose,
  onSave,
}: AdjustSizesSheetProps) {
  const [draft, setDraft] = useState<Partial<Record<FingerName, string>>>({});

  useEffect(() => {
    if (visible) {
      setDraft({ ...currentAdjustments });
    }
  }, [visible, currentAdjustments]);

  const handleStep = (finger: FingerName, direction: 'wider' | 'narrower') => {
    const item = measurements[finger];
    const current = draft[finger] ?? item?.size ?? item?.alt_size ?? '5';
    const next = stepSizeLabel(current, direction);
    setDraft((prev) => ({ ...prev, [finger]: next }));
  };

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <View style={styles.backdrop}>
        <View style={styles.sheet}>
          <View style={styles.handle} />
          <View style={styles.header}>
            <Text style={styles.title}>
              Adjust {hand === 'left' ? 'Left' : 'Right'} Hand Sizes
            </Text>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Close size adjustment sheet"
              onPress={onClose}
              style={styles.closeBtn}
            >
              <Ionicons name="close" size={20} color={Colors.textPrimary} />
            </Pressable>
          </View>
          <Text style={styles.subtitle}>
            Lower numbers (0) are wider; higher numbers (11) are narrower.
          </Text>

          <ScrollView style={styles.list}>
            {FINGER_ORDER.map((finger) => {
              const item = measurements[finger];
              if (!item) {
                return null;
              }
              const baseSize = item.size ?? item.alt_size ?? '5';
              const activeSize = draft[finger] ?? baseSize;
              const isAdjusted = draft[finger] !== undefined && draft[finger] !== baseSize;

              return (
                <View key={finger} style={styles.row}>
                  <View style={styles.fingerMeta}>
                    <Text style={styles.fingerLabel}>{FINGER_LABELS[finger]}</Text>
                    {isAdjusted ? (
                      <View style={styles.adjustedBadge}>
                        <Text style={styles.adjustedText}>Adjusted</Text>
                      </View>
                    ) : null}
                  </View>

                  <View style={styles.stepper}>
                    <Pressable
                      accessibilityRole="button"
                      accessibilityLabel={`Make ${FINGER_LABELS[finger]} wider`}
                      onPress={() => handleStep(finger, 'wider')}
                      style={styles.stepBtn}
                    >
                      <Ionicons name="remove" size={18} color={Colors.textPrimary} />
                    </Pressable>
                    <Text style={styles.sizeValue}>{activeSize}</Text>
                    <Pressable
                      accessibilityRole="button"
                      accessibilityLabel={`Make ${FINGER_LABELS[finger]} narrower`}
                      onPress={() => handleStep(finger, 'narrower')}
                      style={styles.stepBtn}
                    >
                      <Ionicons name="add" size={18} color={Colors.textPrimary} />
                    </Pressable>
                  </View>
                </View>
              );
            })}
          </ScrollView>

          <View style={styles.actions}>
            <View style={styles.actionHalf}>
              <OutlinedButton label="Cancel" onPress={onClose} />
            </View>
            <View style={styles.actionHalf}>
              <PrimaryButton label="Save Sizes" onPress={() => onSave(draft)} />
            </View>
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    backgroundColor: Colors.overlayPillBg,
    justifyContent: 'flex-end',
  },
  sheet: {
    backgroundColor: Colors.surface,
    borderTopLeftRadius: Radii.xl,
    borderTopRightRadius: Radii.xl,
    padding: Spacing.xl,
    maxHeight: '82%',
    gap: Spacing.md,
  },
  handle: {
    alignSelf: 'center',
    width: 40,
    height: 4,
    borderRadius: Radii.pill,
    backgroundColor: Colors.border,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  title: {
    fontFamily: Fonts.heading,
    fontSize: 20,
    color: Colors.textPrimary,
  },
  closeBtn: {
    width: TouchTarget.minWidth,
    height: TouchTarget.minHeight,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: Radii.pill,
  },
  subtitle: {
    fontFamily: Fonts.body,
    fontSize: 13,
    color: Colors.textSecondary,
  },
  list: {
    maxHeight: 310,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: Spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: Colors.border,
  },
  fingerMeta: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.sm,
  },
  fingerLabel: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 15,
    color: Colors.textPrimary,
  },
  adjustedBadge: {
    backgroundColor: Colors.mistBlue,
    paddingHorizontal: Spacing.sm,
    paddingVertical: 2,
    borderRadius: Radii.pill,
  },
  adjustedText: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 11,
    color: Colors.primary,
  },
  stepper: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.sm,
  },
  stepBtn: {
    width: TouchTarget.minWidth,
    height: TouchTarget.minHeight,
    borderRadius: Radii.pill,
    borderWidth: 1,
    borderColor: Colors.border,
    backgroundColor: Colors.canvas,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sizeValue: {
    width: 34,
    textAlign: 'center',
    fontFamily: Fonts.mono,
    fontSize: 16,
    color: Colors.textPrimary,
  },
  actions: {
    flexDirection: 'row',
    gap: Spacing.md,
    paddingTop: Spacing.sm,
  },
  actionHalf: {
    flex: 1,
  },
});
