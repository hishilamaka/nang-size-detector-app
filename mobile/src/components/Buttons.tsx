import type { ReactNode } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Colors, Fonts, Radii, Spacing, TouchTarget } from '../theme/tokens';

interface ActionButtonProps {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  accessibilityLabel?: string;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

export function PrimaryButton({
  label,
  onPress,
  disabled = false,
  accessibilityLabel,
  leftIcon,
  rightIcon,
}: ActionButtonProps) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.base,
        disabled ? styles.primaryDisabled : styles.primaryEnabled,
        pressed && !disabled && styles.pressed,
      ]}
    >
      {leftIcon ? <View style={styles.leftIconWrap}>{leftIcon}</View> : null}
      <Text style={[styles.primaryText, disabled && styles.primaryDisabledText]}>{label}</Text>
      {rightIcon ? <View style={styles.rightIconWrap}>{rightIcon}</View> : null}
    </Pressable>
  );
}

export function OutlinedButton({
  label,
  onPress,
  disabled = false,
  accessibilityLabel,
  leftIcon,
  rightIcon,
}: ActionButtonProps) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.base,
        styles.outlined,
        disabled && styles.outlinedDisabled,
        pressed && !disabled && styles.pressed,
      ]}
    >
      {leftIcon ? <View style={styles.leftIconWrap}>{leftIcon}</View> : null}
      <Text style={styles.outlinedText}>{label}</Text>
      {rightIcon ? <View style={styles.rightIconWrap}>{rightIcon}</View> : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: 50,
    minWidth: TouchTarget.minWidth,
    borderRadius: Radii.pill,
    paddingHorizontal: Spacing.xl,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
  },
  primaryEnabled: {
    backgroundColor: Colors.primary,
  },
  primaryDisabled: {
    backgroundColor: Colors.disabledBg,
  },
  primaryText: {
    fontFamily: Fonts.bodySemiBold,
    fontSize: 15,
    color: Colors.onPrimary,
  },
  primaryDisabledText: {
    color: Colors.disabledText,
  },
  outlined: {
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
  },
  outlinedDisabled: {
    opacity: 0.6,
  },
  outlinedText: {
    fontFamily: Fonts.bodySemiBold,
    fontSize: 15,
    color: Colors.textPrimary,
  },
  leftIconWrap: {
    marginRight: Spacing.sm,
  },
  rightIconWrap: {
    marginLeft: Spacing.sm,
  },
  pressed: {
    opacity: 0.88,
  },
});
