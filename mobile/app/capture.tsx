import { Ionicons } from '@expo/vector-icons';
import { CameraView, useCameraPermissions } from 'expo-camera';
import { File } from 'expo-file-system';
import * as ImageManipulator from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import { useRouter } from 'expo-router';
import { useRef, useState } from 'react';
import {
  ActivityIndicator,
  Image,
  Linking,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ApiClientError, measurePhoto } from '../src/api/client';
import type { HandSide, PhotoType } from '../src/api/types';
import { OutlinedButton, PrimaryButton } from '../src/components/Buttons';
import { CameraGuideOverlay } from '../src/components/CameraGuideOverlay';
import { RetakeModal } from '../src/components/RetakeModal';
import { StepHeader } from '../src/components/StepHeader';
import { useSizingStore } from '../src/store/useSizingStore';
import { Colors, Fonts, Radii, Spacing, TouchTarget } from '../src/theme/tokens';

interface CapturedDraft {
  uri: string;
  width: number;
  height: number;
  mimeType?: string;
}

const MAX_LONG_SIDE_PX = 3000;

const PHOTO_PROGRESS_SLOTS: Array<{ hand: HandSide; photoType: PhotoType; label: string }> = [
  { hand: 'left', photoType: 'fingers', label: 'L Fingers' },
  { hand: 'left', photoType: 'thumb', label: 'L Thumb' },
  { hand: 'right', photoType: 'fingers', label: 'R Fingers' },
  { hand: 'right', photoType: 'thumb', label: 'R Thumb' },
];

const CAPTURE_TIPS: Array<{
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
}> = [
  { icon: 'hand-left-outline', label: 'Fingers\nseparated' },
  { icon: 'hand-right-outline', label: 'Keep palm\nflat' },
  { icon: 'cash-outline', label: 'Note fully\nvisible' },
  { icon: 'sunny-outline', label: 'No shadow\nor glare' },
];

export default function CaptureScreen() {
  const router = useRouter();
  const cameraRef = useRef<CameraView>(null);
  const [permission, requestPermission] = useCameraPermissions();

  const selectedHand = useSizingStore((s) => s.selectedHand);
  const photoType = useSizingStore((s) => s.photoType);
  const flashEnabled = useSizingStore((s) => s.flashEnabled);
  const captures = useSizingStore((s) => s.captures);
  const setSelectedHand = useSizingStore((s) => s.setSelectedHand);
  const setPhotoType = useSizingStore((s) => s.setPhotoType);
  const toggleFlash = useSizingStore((s) => s.toggleFlash);
  const recordMeasurement = useSizingStore((s) => s.recordMeasurement);
  const isHandComplete = useSizingStore((s) => s.isHandComplete);

  const [cameraReady, setCameraReady] = useState(false);
  const [draft, setDraft] = useState<CapturedDraft | null>(null);
  const [measuring, setMeasuring] = useState(false);
  const [modalState, setModalState] = useState<{
    visible: boolean;
    title: string;
    message: string;
    buttonLabel: string;
  }>({
    visible: false,
    title: '',
    message: '',
    buttonLabel: 'Retake',
  });

  const currentHandComplete = isHandComplete(selectedHand);
  const otherHand: HandSide = selectedHand === 'left' ? 'right' : 'left';
  const otherHandComplete = isHandComplete(otherHand);
  const anyHandComplete = isHandComplete('left') || isHandComplete('right');

  const handleCapture = async () => {
    if (!cameraRef.current || !cameraReady || measuring) {
      return;
    }
    try {
      const pic = await cameraRef.current.takePictureAsync({ quality: 0.92 });
      if (pic?.uri) {
        setDraft({
          uri: pic.uri,
          width: pic.width,
          height: pic.height,
          mimeType: 'image/jpeg',
        });
      }
    } catch {
      setModalState({
        visible: true,
        title: 'Camera unavailable',
        message: 'Could not capture a photo. Please try again or pick a photo from your gallery.',
        buttonLabel: 'OK',
      });
    }
  };

  const handlePickGallery = async () => {
    if (measuring) {
      return;
    }
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      quality: 1,
    });
    if (!result.canceled && result.assets[0]) {
      const asset = result.assets[0];
      setDraft({
        uri: asset.uri,
        width: asset.width,
        height: asset.height,
        mimeType: asset.mimeType ?? 'image/jpeg',
      });
    }
  };

  const handleUsePhoto = async () => {
    if (!draft || measuring) {
      return;
    }
    setMeasuring(true);
    try {
      // Resize only if long side exceeds 3000 px, preserving high resolution at JPEG 0.9
      const actions: ImageManipulator.Action[] = [];
      const longSide = Math.max(draft.width, draft.height);
      if (longSide > MAX_LONG_SIDE_PX) {
        if (draft.width >= draft.height) {
          actions.push({ resize: { width: MAX_LONG_SIDE_PX } });
        } else {
          actions.push({ resize: { height: MAX_LONG_SIDE_PX } });
        }
      }
      const processed = await ImageManipulator.manipulateAsync(draft.uri, actions, {
        compress: 0.9,
        format: ImageManipulator.SaveFormat.JPEG,
      });

      const response = await measurePhoto({
        image: new File(processed.uri),
        mimeType: 'image/jpeg',
        fileName: `${selectedHand}_${photoType}.jpg`,
        hand: selectedHand,
        photoType,
      });

      if (response.status === 'retake') {
        setModalState({
          visible: true,
          title: 'Please retake this photo',
          message: response.message,
          buttonLabel: 'Retake',
        });
        return;
      }

      recordMeasurement(response);
      setDraft(null);

      // Advance smoothly through the 4-photo workflow using fresh store state
      const latestState = useSizingStore.getState();
      const updatedHand = latestState.captures[selectedHand];
      const isOtherDone = latestState.isHandComplete(otherHand);
      if (!updatedHand.thumb) {
        setPhotoType('thumb');
      } else if (!updatedHand.fingers) {
        setPhotoType('fingers');
      } else if (isOtherDone) {
        router.push('/results');
      }
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.message
          : 'Could not process this photo right now. Please try again.';
      setModalState({
        visible: true,
        title: 'Connection issue',
        message: msg,
        buttonLabel: 'Try Again',
      });
    } finally {
      setMeasuring(false);
    }
  };

  const renderPermissionDenied = () => (
    <View style={styles.permissionCard}>
      <View style={styles.permissionIcon}>
        <Ionicons name="camera-outline" size={32} color={Colors.primary} />
      </View>
      <Text style={styles.permissionTitle}>Camera access is needed</Text>
      <Text style={styles.permissionBody}>
        Nang Size Detector needs camera permission to photograph your hand beside the Nepali Rs 5
        reference note. Photos stay in memory only during measurement.
      </Text>
      {permission?.canAskAgain ? (
        <PrimaryButton label="Allow Camera" onPress={() => void requestPermission()} />
      ) : (
        <PrimaryButton label="Open Settings" onPress={() => void Linking.openSettings()} />
      )}
      <OutlinedButton label="Pick from Gallery Instead" onPress={() => void handlePickGallery()} />
    </View>
  );

  return (
    <SafeAreaView style={styles.safeArea}>
      <View style={styles.bgBlobTopRight} pointerEvents="none" />
      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <StepHeader step={2} onBack={() => router.back()} />

        <Text style={styles.title}>Let&apos;s measure your nails</Text>
        <Text style={styles.subtitle}>
          Position your hand inside the guide to get accurate measurements.
        </Text>

        {/* Left / Right Hand Segmented Toggle */}
        <View style={styles.segmentedTrack}>
          {(['left', 'right'] as const).map((hand) => {
            const active = selectedHand === hand;
            return (
              <Pressable
                key={hand}
                accessibilityRole="tab"
                accessibilityState={{ selected: active }}
                accessibilityLabel={hand === 'left' ? 'Left Hand' : 'Right Hand'}
                onPress={() => {
                  setSelectedHand(hand);
                  setDraft(null);
                }}
                style={[styles.segmentTab, active && styles.segmentTabActive]}
              >
                <Text style={[styles.segmentTabText, active && styles.segmentTabTextActive]}>
                  {hand === 'left' ? 'Left Hand' : 'Right Hand'}
                </Text>
              </Pressable>
            );
          })}
        </View>

        {/* Fingers / Thumb Sub-toggle */}
        <View style={styles.subToggleRow}>
          {(
            [
              { type: 'fingers', num: '1', label: 'Four Fingers' },
              { type: 'thumb', num: '2', label: 'Thumb Only' },
            ] as const
          ).map((opt) => {
            const active = photoType === opt.type;
            const done = Boolean(captures[selectedHand][opt.type]);
            return (
              <Pressable
                key={opt.type}
                accessibilityRole="button"
                accessibilityState={{ selected: active }}
                accessibilityLabel={opt.label}
                onPress={() => {
                  setPhotoType(opt.type);
                  setDraft(null);
                }}
                style={[styles.subPill, active && styles.subPillActive]}
              >
                <View style={[styles.subNumBadge, active && styles.subNumBadgeActive]}>
                  {done ? (
                    <Ionicons
                      name="checkmark"
                      size={12}
                      color={active ? Colors.onPrimary : Colors.onSoftSage}
                    />
                  ) : (
                    <Text style={[styles.subNumText, active && styles.subNumTextActive]}>
                      {opt.num}
                    </Text>
                  )}
                </View>
                <Text style={[styles.subPillLabel, active && styles.subPillLabelActive]}>
                  {opt.label}
                </Text>
              </Pressable>
            );
          })}
        </View>

        {/* 4-photo progress chips */}
        <View style={styles.progressChipsRow}>
          {PHOTO_PROGRESS_SLOTS.map((slot) => {
            const isDone = Boolean(captures[slot.hand][slot.photoType]);
            const isCurrent = selectedHand === slot.hand && photoType === slot.photoType;
            return (
              <Pressable
                key={`${slot.hand}-${slot.photoType}`}
                accessibilityRole="button"
                accessibilityLabel={`${slot.label}${isDone ? ', completed' : ''}`}
                onPress={() => {
                  setSelectedHand(slot.hand);
                  setPhotoType(slot.photoType);
                  setDraft(null);
                }}
                style={[
                  styles.slotChip,
                  isDone && styles.slotChipDone,
                  isCurrent && styles.slotChipCurrent,
                ]}
              >
                <Text
                  style={[
                    styles.slotChipText,
                    isDone && styles.slotChipTextDone,
                    isCurrent && styles.slotChipTextCurrent,
                  ]}
                >
                  {slot.label}
                  {isDone ? ' ✓' : ''}
                </Text>
              </Pressable>
            );
          })}
        </View>

        {/* Camera / Preview / Permission View */}
        {draft ? (
          <View style={styles.viewfinderCard}>
            <Image source={{ uri: draft.uri }} style={styles.previewImage} resizeMode="cover" />
            {measuring ? (
              <View style={styles.measuringOverlay}>
                <ActivityIndicator size="large" color={Colors.onPrimary} />
                <Text style={styles.measuringText}>Measuring your nails...</Text>
              </View>
            ) : null}
          </View>
        ) : !permission ? (
          <View style={styles.viewfinderPlaceholder}>
            <ActivityIndicator color={Colors.primary} />
          </View>
        ) : !permission.granted ? (
          renderPermissionDenied()
        ) : (
          <View style={styles.viewfinderCard}>
            <CameraView
              ref={cameraRef}
              style={styles.camera}
              facing="back"
              flash={flashEnabled ? 'on' : 'off'}
              onCameraReady={() => setCameraReady(true)}
            />
            <View style={styles.overlayWrap} pointerEvents="none">
              <CameraGuideOverlay hand={selectedHand} photoType={photoType} />
            </View>

            <View style={styles.topChipsRow} pointerEvents="none">
              <View style={styles.calibChip}>
                <Ionicons name="card-outline" size={13} color={Colors.primary} />
                <Text style={styles.calibChipText}>Rs 5 note scale</Text>
              </View>
              {cameraReady ? (
                <View style={styles.readyChip}>
                  <Ionicons name="checkmark-circle-outline" size={13} color={Colors.onSoftSage} />
                  <Text style={styles.readyChipText}>Ready</Text>
                </View>
              ) : null}
            </View>

            <View style={styles.bottomGuidePill} pointerEvents="none">
              <Text style={styles.bottomGuideText}>
                {photoType === 'fingers'
                  ? 'Fit your 4 fingers (index-pinky) inside the guide. Hold 25-30 cm above table.'
                  : 'Center your thumb inside the guide. Hold 25-30 cm directly above table.'}
              </Text>
            </View>
          </View>
        )}

        <View style={styles.scaleCaptionRow}>
          <Text style={styles.scaleCaption}>
            Reference note (Nepali Rs 5 note) sets millimeter scale
          </Text>
          <Text style={styles.distanceCaption}>25-30 cm</Text>
        </View>

        {/* Horizontal checklist strip matching editorial layout */}
        <View style={styles.tipsBar}>
          {CAPTURE_TIPS.map((tip, idx) => (
            <View
              key={tip.label}
              style={[styles.tipCol, idx < CAPTURE_TIPS.length - 1 && styles.tipColDivider]}
            >
              <Ionicons name={tip.icon} size={18} color={Colors.textPrimary} />
              <Text style={styles.tipLabel}>{tip.label}</Text>
            </View>
          ))}
        </View>

        {/* Offer next hand or results when current hand is measured */}
        {currentHandComplete && !draft ? (
          <View style={styles.completeBanner}>
            <Text style={styles.completeBannerText}>
              {selectedHand === 'left' ? 'Left' : 'Right'} hand captured!
            </Text>
            <View style={styles.completeActions}>
              {!otherHandComplete ? (
                <View style={styles.actionHalf}>
                  <OutlinedButton
                    label={`Measure ${otherHand === 'left' ? 'Left' : 'Right'} Hand`}
                    onPress={() => {
                      setSelectedHand(otherHand);
                      setPhotoType('fingers');
                    }}
                  />
                </View>
              ) : null}
              {anyHandComplete ? (
                <View style={styles.actionHalf}>
                  <PrimaryButton label="View Results" onPress={() => router.push('/results')} />
                </View>
              ) : null}
            </View>
          </View>
        ) : null}

        {/* Bottom Controls */}
        {draft ? (
          <View style={styles.reviewButtonsRow}>
            <View style={styles.actionHalf}>
              <OutlinedButton
                label="Retake"
                disabled={measuring}
                onPress={() => setDraft(null)}
              />
            </View>
            <View style={styles.actionHalf}>
              <PrimaryButton
                label={measuring ? 'Measuring...' : 'Use photo'}
                disabled={measuring}
                onPress={() => void handleUsePhoto()}
              />
            </View>
          </View>
        ) : (
          <View style={styles.controlsRow}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={flashEnabled ? 'Turn flash off' : 'Turn flash on'}
              onPress={toggleFlash}
              style={styles.controlCircle}
            >
              <Ionicons
                name={flashEnabled ? 'flash' : 'flash-outline'}
                size={22}
                color={Colors.textPrimary}
              />
            </Pressable>

            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Take photo"
              disabled={!permission?.granted || !cameraReady}
              onPress={() => void handleCapture()}
              style={({ pressed }) => [
                styles.shutterOuter,
                (!permission?.granted || !cameraReady) && styles.shutterDisabled,
                pressed && styles.pressed,
              ]}
            >
              <View style={styles.shutterInner} />
            </Pressable>

            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Pick photo from gallery"
              onPress={() => void handlePickGallery()}
              style={styles.controlCircle}
            >
              <Ionicons name="images-outline" size={22} color={Colors.textPrimary} />
            </Pressable>
          </View>
        )}
      </ScrollView>

      <RetakeModal
        visible={modalState.visible}
        title={modalState.title}
        message={modalState.message}
        buttonLabel={modalState.buttonLabel}
        onDismiss={() => {
          setModalState((prev) => ({ ...prev, visible: false }));
          if (modalState.buttonLabel === 'Retake') {
            setDraft(null);
          }
        }}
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
    fontSize: 27,
    lineHeight: 33,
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
    marginBottom: Spacing.md,
  },
  segmentedTrack: {
    flexDirection: 'row',
    backgroundColor: Colors.mistBlue,
    borderRadius: Radii.pill,
    padding: 4,
    marginBottom: Spacing.sm,
  },
  segmentTab: {
    flex: 1,
    minHeight: TouchTarget.minHeight,
    borderRadius: Radii.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  segmentTabActive: {
    backgroundColor: Colors.primary,
  },
  segmentTabText: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 13,
    color: Colors.textSecondary,
  },
  segmentTabTextActive: {
    fontFamily: Fonts.bodySemiBold,
    color: Colors.onPrimary,
  },
  subToggleRow: {
    flexDirection: 'row',
    gap: Spacing.sm,
    marginBottom: Spacing.sm,
  },
  subPill: {
    flex: 1,
    minHeight: TouchTarget.minHeight,
    borderRadius: Radii.pill,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: Spacing.xs,
    paddingHorizontal: Spacing.md,
  },
  subPillActive: {
    borderColor: Colors.primary,
    backgroundColor: Colors.mistBlue,
  },
  subNumBadge: {
    width: 22,
    height: 22,
    borderRadius: Radii.pill,
    backgroundColor: Colors.mistBlue,
    alignItems: 'center',
    justifyContent: 'center',
  },
  subNumBadgeActive: {
    backgroundColor: Colors.primary,
  },
  subNumText: {
    fontFamily: Fonts.bodySemiBold,
    fontSize: 11,
    color: Colors.textSecondary,
  },
  subNumTextActive: {
    color: Colors.onPrimary,
  },
  subPillLabel: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 12,
    color: Colors.textSecondary,
  },
  subPillLabelActive: {
    fontFamily: Fonts.bodySemiBold,
    color: Colors.textPrimary,
  },
  progressChipsRow: {
    flexDirection: 'row',
    gap: Spacing.xs,
    marginBottom: Spacing.md,
  },
  slotChip: {
    flex: 1,
    minHeight: 32,
    borderRadius: Radii.pill,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 4,
  },
  slotChipDone: {
    backgroundColor: Colors.softSage,
    borderColor: Colors.softSage,
  },
  slotChipCurrent: {
    borderColor: Colors.primary,
    borderWidth: 1.5,
  },
  slotChipText: {
    fontFamily: Fonts.body,
    fontSize: 10,
    color: Colors.textSecondary,
  },
  slotChipTextDone: {
    fontFamily: Fonts.bodyMedium,
    color: Colors.onSoftSage,
  },
  slotChipTextCurrent: {
    fontFamily: Fonts.bodySemiBold,
    color: Colors.textPrimary,
  },
  viewfinderCard: {
    height: 360,
    borderRadius: Radii.xl,
    overflow: 'hidden',
    backgroundColor: Colors.textPrimary,
    marginBottom: Spacing.sm,
  },
  viewfinderPlaceholder: {
    height: 360,
    borderRadius: Radii.xl,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: Spacing.sm,
  },
  camera: {
    position: 'absolute',
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
  },
  previewImage: {
    width: '100%',
    height: '100%',
  },
  overlayWrap: {
    position: 'absolute',
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
  },
  topChipsRow: {
    position: 'absolute',
    top: Spacing.md,
    left: Spacing.md,
    right: Spacing.md,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  calibChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: Colors.surface,
    paddingHorizontal: Spacing.md,
    paddingVertical: 5,
    borderRadius: Radii.pill,
  },
  calibChipText: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 11,
    color: Colors.textPrimary,
  },
  readyChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: Colors.softSage,
    paddingHorizontal: Spacing.md,
    paddingVertical: 5,
    borderRadius: Radii.pill,
  },
  readyChipText: {
    fontFamily: Fonts.bodySemiBold,
    fontSize: 11,
    color: Colors.onSoftSage,
  },
  bottomGuidePill: {
    position: 'absolute',
    bottom: Spacing.md,
    left: Spacing.md,
    right: Spacing.md,
    backgroundColor: Colors.overlayPillBg,
    borderRadius: Radii.pill,
    paddingHorizontal: Spacing.md,
    paddingVertical: Spacing.sm,
  },
  bottomGuideText: {
    fontFamily: Fonts.bodyMedium,
    fontSize: 11,
    lineHeight: 15,
    color: Colors.onPrimary,
    textAlign: 'center',
  },
  measuringOverlay: {
    position: 'absolute',
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    backgroundColor: Colors.overlayPillBg,
    alignItems: 'center',
    justifyContent: 'center',
    gap: Spacing.md,
  },
  measuringText: {
    fontFamily: Fonts.bodySemiBold,
    fontSize: 15,
    color: Colors.onPrimary,
  },
  permissionCard: {
    backgroundColor: Colors.surface,
    borderRadius: Radii.xl,
    borderWidth: 1,
    borderColor: Colors.border,
    padding: Spacing.xl,
    gap: Spacing.md,
    marginBottom: Spacing.md,
  },
  permissionIcon: {
    width: 56,
    height: 56,
    borderRadius: Radii.pill,
    backgroundColor: Colors.mistBlue,
    alignItems: 'center',
    justifyContent: 'center',
    alignSelf: 'center',
  },
  permissionTitle: {
    fontFamily: Fonts.heading,
    fontSize: 20,
    color: Colors.textPrimary,
    textAlign: 'center',
  },
  permissionBody: {
    fontFamily: Fonts.body,
    fontSize: 13,
    lineHeight: 19,
    color: Colors.textSecondary,
    textAlign: 'center',
  },
  scaleCaptionRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: Spacing.sm,
    gap: Spacing.sm,
  },
  scaleCaption: {
    flex: 1,
    fontFamily: Fonts.body,
    fontSize: 11,
    color: Colors.textSecondary,
  },
  distanceCaption: {
    fontFamily: Fonts.mono,
    fontSize: 11,
    color: Colors.primary,
  },
  tipsBar: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: Spacing.sm,
    marginBottom: Spacing.md,
  },
  tipCol: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
    paddingHorizontal: 2,
  },
  tipColDivider: {
    borderRightWidth: 1,
    borderRightColor: Colors.border,
  },
  tipLabel: {
    fontFamily: Fonts.body,
    fontSize: 10.5,
    lineHeight: 13.5,
    color: Colors.textPrimary,
    textAlign: 'center',
  },
  completeBanner: {
    backgroundColor: Colors.softSage,
    borderRadius: Radii.md,
    padding: Spacing.md,
    gap: Spacing.sm,
    marginBottom: Spacing.md,
  },
  completeBannerText: {
    fontFamily: Fonts.bodySemiBold,
    fontSize: 13,
    color: Colors.onSoftSage,
    textAlign: 'center',
  },
  completeActions: {
    flexDirection: 'row',
    gap: Spacing.sm,
  },
  reviewButtonsRow: {
    flexDirection: 'row',
    gap: Spacing.md,
  },
  actionHalf: {
    flex: 1,
  },
  controlsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-evenly',
    paddingVertical: Spacing.xs,
  },
  controlCircle: {
    width: 48,
    height: 48,
    borderRadius: Radii.pill,
    backgroundColor: Colors.mistBlue,
    borderWidth: 1,
    borderColor: Colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  shutterOuter: {
    width: 72,
    height: 72,
    borderRadius: Radii.pill,
    borderWidth: 2,
    borderColor: Colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: Colors.surface,
  },
  shutterInner: {
    width: 58,
    height: 58,
    borderRadius: Radii.pill,
    backgroundColor: Colors.primary,
  },
  shutterDisabled: {
    opacity: 0.45,
  },
  pressed: {
    opacity: 0.85,
  },
});
