import { Ionicons } from '@expo/vector-icons';
import { Fragment } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { Colors, Fonts, Radii, Spacing, TouchTarget } from '../theme/tokens';

interface StepHeaderProps {
  step: 1 | 2 | 3;
  onBack?: () => void;
}

function LotusMark() {
  return (
    <Svg width={44} height={26} viewBox="0 0 44 26" accessibilityElementsHidden>
      {/* Center petal */}
      <Path
        d="M22 3 C25.5 9, 25.5 17, 22 23 C18.5 17, 18.5 9, 22 3 Z"
        fill={Colors.mistBlue}
        stroke={Colors.primary}
        strokeWidth={1.3}
      />
      {/* Inner left & right petals */}
      <Path
        d="M22 23 C16 19, 12 13, 12 7 C16 8, 19.5 13, 22 23 Z"
        fill={Colors.mistBlue}
        stroke={Colors.primary}
        strokeWidth={1.3}
      />
      <Path
        d="M22 23 C28 19, 32 13, 32 7 C28 8, 24.5 13, 22 23 Z"
        fill={Colors.mistBlue}
        stroke={Colors.primary}
        strokeWidth={1.3}
      />
      {/* Outer left & right petals */}
      <Path
        d="M22 23 C13 22, 6 18, 4 12 C9 12, 15 16, 22 23 Z"
        fill="none"
        stroke={Colors.dustyBlue}
        strokeWidth={1.3}
      />
      <Path
        d="M22 23 C31 22, 38 18, 40 12 C35 12, 29 16, 22 23 Z"
        fill="none"
        stroke={Colors.dustyBlue}
        strokeWidth={1.3}
      />
    </Svg>
  );
}

export function StepHeader({ step, onBack }: StepHeaderProps) {
  return (
    <View style={styles.wrapper}>
      <View style={styles.topRow}>
        {step === 1 ? (
          <View style={styles.sideSlot} />
        ) : (
          <View style={styles.sideSlot}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Go back"
              onPress={onBack}
              style={styles.backButton}
            >
              <Ionicons name="chevron-back" size={22} color={Colors.textPrimary} />
            </Pressable>
          </View>
        )}

        <View style={styles.brandCenter}>
          <LotusMark />
          <Text style={styles.brandTitle}>Nang Size Detector</Text>
        </View>

        <View style={styles.sideSlot} />
      </View>

      <View style={styles.stepperRow} accessibilityLabel={`Step ${step} of 3`}>
        {[1, 2, 3].map((idx, i) => {
          const isCompleted = idx < step;
          const isCurrent = idx === step;
          const isActive = idx <= step;

          return (
            <Fragment key={idx}>
              <View
                style={[
                  styles.stepCircle,
                  isActive ? styles.stepCircleActive : styles.stepCircleInactive,
                ]}
              >
                {isCompleted ? (
                  <Ionicons name="checkmark" size={14} color={Colors.onPrimary} />
                ) : (
                  <Text
                    style={[
                      styles.stepNumber,
                      isCurrent ? styles.stepNumberActive : styles.stepNumberInactive,
                    ]}
                  >
                    {idx}
                  </Text>
                )}
              </View>
              {i < 2 ? (
                <View
                  style={[
                    styles.connector,
                    idx < step ? styles.connectorActive : styles.connectorInactive,
                  ]}
                />
              ) : null}
            </Fragment>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    gap: Spacing.sm,
    marginBottom: Spacing.md,
  },
  topRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    minHeight: TouchTarget.minHeight,
  },
  sideSlot: {
    width: TouchTarget.minWidth,
    alignItems: 'flex-start',
    justifyContent: 'center',
  },
  brandCenter: {
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
  },
  brandTitle: {
    fontFamily: Fonts.heading,
    fontSize: 15,
    color: Colors.textPrimary,
  },
  backButton: {
    width: TouchTarget.minWidth,
    height: TouchTarget.minHeight,
    borderRadius: Radii.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepperRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: Spacing.xxxl,
  },
  stepCircle: {
    width: 26,
    height: 26,
    borderRadius: Radii.pill,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1.5,
  },
  stepCircleActive: {
    backgroundColor: Colors.primary,
    borderColor: Colors.primary,
  },
  stepCircleInactive: {
    backgroundColor: Colors.surface,
    borderColor: Colors.border,
  },
  stepNumber: {
    fontFamily: Fonts.bodySemiBold,
    fontSize: 12,
  },
  stepNumberActive: {
    color: Colors.onPrimary,
  },
  stepNumberInactive: {
    color: Colors.textSecondary,
  },
  connector: {
    flex: 1,
    height: 1.5,
    marginHorizontal: Spacing.xs,
  },
  connectorActive: {
    backgroundColor: Colors.primary,
  },
  connectorInactive: {
    backgroundColor: Colors.border,
  },
});
