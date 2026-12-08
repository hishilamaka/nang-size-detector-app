import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { PrimaryButton } from '../src/components/Buttons';
import { Step1Illustration } from '../src/components/Step1Illustration';
import { StepHeader } from '../src/components/StepHeader';
import { useSizingStore } from '../src/store/useSizingStore';
import { Colors, Fonts, Radii, Spacing, TouchTarget } from '../src/theme/tokens';

const CHECKLIST_ITEMS: Array<{
  icon: keyof typeof Ionicons.glyphMap;
  text: string;
}> = [
  {
    icon: 'sunny-outline',
    text: 'Place your hand flat on a plain, well-lit surface.',
  },
  {
    icon: 'hand-left-outline',
    text: 'Capture your four fingers (index, middle, ring, pinky) first, then your thumb separately.',
  },
  {
    icon: 'cash-outline',
    text: 'Place the reference note (Nepali Rs 5 note) beside your hand.',
  },
];

export default function WelcomeScreen() {
  const router = useRouter();
  const consentAccepted = useSizingStore((s) => s.consentAccepted);
  const setConsentChecked = useSizingStore((s) => s.setConsentChecked);
  const acceptConsent = useSizingStore((s) => s.acceptConsent);

  const handleContinue = async () => {
    if (!consentAccepted) {
      return;
    }
    await acceptConsent();
    router.push('/capture');
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <View style={styles.bgBlobTopRight} pointerEvents="none" />
      <View style={styles.bgBlobBottomLeft} pointerEvents="none" />

      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <StepHeader step={1} />

        <Text style={styles.title}>Let&apos;s find your{'\n'}perfect fit</Text>
        <Text style={styles.subtitle}>
          Get your personalized nail sizes in just a few simple steps.
        </Text>

        {/* Hero Illustration */}
        <View style={styles.heroWrap}>
          <Step1Illustration />
          <View style={styles.heroTagRow}>
            <View style={styles.heroTag}>
              <Text style={styles.heroTagText}>2 photos per hand: 4 fingers, then thumb</Text>
            </View>
          </View>
        </View>

        {/* Elevated Before You Begin Card */}
        <View style={styles.checklistCard}>
          <Text style={styles.sectionHeading}>Before you begin</Text>
          {CHECKLIST_ITEMS.map((item, idx) => (
            <View
              key={item.text}
              style={[
                styles.infoRow,
                idx < CHECKLIST_ITEMS.length - 1 && styles.infoRowDivider,
              ]}
            >
              <View style={styles.infoIconCircle}>
                <Ionicons name={item.icon} size={18} color={Colors.primary} />
              </View>
              <Text style={styles.infoText}>{item.text}</Text>
            </View>
          ))}
        </View>

        {/* Privacy Notice */}
        <View style={styles.privacyCard}>
          <View style={styles.privacyLockBadge}>
            <Ionicons name="lock-closed" size={16} color={Colors.onPrimary} />
          </View>
          <Text style={styles.privacyText}>
            Your privacy matters. Your photo is used only to measure your nails and is deleted
            after the measurement process.
          </Text>
        </View>

        {/* Consent Gate */}
        <Pressable
          accessibilityRole="checkbox"
          accessibilityLabel="I agree to the photo measurement and privacy terms."
          accessibilityState={{ checked: consentAccepted }}
          onPress={() => setConsentChecked(!consentAccepted)}
          style={styles.consentRow}
        >
          <View style={[styles.checkbox, consentAccepted && styles.checkboxChecked]}>
            {consentAccepted ? (
              <Ionicons name="checkmark" size={15} color={Colors.onPrimary} />
            ) : null}
          </View>
          <Text style={styles.consentText}>
            I agree to the photo measurement and privacy terms.
          </Text>
        </Pressable>

        <PrimaryButton
          label="Continue"
          disabled={!consentAccepted}
          onPress={() => void handleContinue()}
          accessibilityLabel="Continue to hand capture"
          rightIcon={
            <Ionicons
              name="chevron-forward"
              size={18}
              color={consentAccepted ? Colors.onPrimary : Colors.disabledText}
            />
          }
        />

        <View style={styles.footerRow}>
          <Ionicons name="time-outline" size={14} color={Colors.textSecondary} />
          <Text style={styles.footerCaption}>Takes less than a minute.</Text>
        </View>
      </ScrollView>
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
    width: 180,
    height: 180,
    borderRadius: Radii.pill,
    backgroundColor: Colors.blushBlob,
    opacity: 0.75,
  },
  bgBlobBottomLeft: {
    position: 'absolute',
    bottom: -60,
    left: -60,
    width: 210,
    height: 210,
    borderRadius: Radii.pill,
    backgroundColor: Colors.blushBlob,
    opacity: 0.55,
  },
  scrollContent: {
    paddingHorizontal: Spacing.xl,
    paddingBottom: Spacing.xxxl,
  },
  title: {
    fontFamily: Fonts.heading,
    fontSize: 30,
    lineHeight: 37,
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
    marginBottom: Spacing.sm,
    paddingHorizontal: Spacing.md,
  },
  heroWrap: {
    marginBottom: Spacing.md,
    alignItems: 'center',
  },
  heroTagRow: {
    marginTop: -Spacing.xs,
    alignItems: 'center',
  },
  heroTag: {
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    paddingHorizontal: Spacing.md,
    paddingVertical: 5,
    borderRadius: Radii.pill,
  },
  heroTagText: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 11,
    color: Colors.primary,
  },
  checklistCard: {
    backgroundColor: Colors.surface,
    borderRadius: Radii.xl,
    borderWidth: 1,
    borderColor: Colors.border,
    paddingHorizontal: Spacing.lg,
    paddingVertical: Spacing.md,
    marginBottom: Spacing.md,
  },
  sectionHeading: {
    fontFamily: Fonts.heading,
    fontSize: 19,
    color: Colors.textPrimary,
    textAlign: 'center',
    marginBottom: Spacing.xs,
  },
  infoRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.md,
    paddingVertical: Spacing.sm,
  },
  infoRowDivider: {
    borderBottomWidth: 1,
    borderBottomColor: Colors.border,
  },
  infoIconCircle: {
    width: 36,
    height: 36,
    borderRadius: Radii.pill,
    backgroundColor: Colors.mistBlue,
    alignItems: 'center',
    justifyContent: 'center',
  },
  infoText: {
    flex: 1,
    fontFamily: Fonts.body,
    fontSize: 12.5,
    lineHeight: 18,
    color: Colors.textPrimary,
  },
  privacyCard: {
    backgroundColor: Colors.mistBlue,
    borderRadius: Radii.lg,
    padding: Spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.md,
    marginBottom: Spacing.md,
  },
  privacyLockBadge: {
    width: 34,
    height: 34,
    borderRadius: Radii.pill,
    backgroundColor: Colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  privacyText: {
    flex: 1,
    fontFamily: Fonts.body,
    fontSize: 11.5,
    lineHeight: 17,
    color: Colors.textPrimary,
  },
  consentRow: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: TouchTarget.minHeight,
    gap: Spacing.md,
    marginBottom: Spacing.md,
  },
  checkbox: {
    width: 22,
    height: 22,
    borderRadius: Radii.pill,
    borderWidth: 1.5,
    borderColor: Colors.primary,
    backgroundColor: Colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  checkboxChecked: {
    backgroundColor: Colors.primary,
  },
  consentText: {
    flex: 1,
    fontFamily: Fonts.body,
    fontSize: 12.5,
    lineHeight: 18,
    color: Colors.textPrimary,
  },
  footerRow: {
    marginTop: Spacing.sm,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  footerCaption: {
    fontFamily: Fonts.body,
    fontSize: 12,
    color: Colors.textSecondary,
  },
});
