import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import type {
  FingerMeasurement,
  FingerName,
  HandSide,
  MeasureSuccessResponse,
  PhotoType,
} from '../api/types';
import { CONSENT_TEXT_VERSION, mergeHandMeasurements } from '../utils/sizing';

const CONSENT_STORAGE_KEY = 'nang_size_detector_consent_v1';

export interface HandCaptureSet {
  fingers?: MeasureSuccessResponse;
  thumb?: MeasureSuccessResponse;
}

interface SizingState {
  consentAccepted: boolean;
  consentTimestamp: string | null;
  consentVersion: string | null;
  selectedHand: HandSide;
  photoType: PhotoType;
  flashEnabled: boolean;
  captures: Record<HandSide, HandCaptureSet>;
  adjustments: Record<HandSide, Partial<Record<FingerName, string>>>;

  hydrateConsent: () => Promise<void>;
  acceptConsent: () => Promise<void>;
  setConsentChecked: (checked: boolean) => void;
  setSelectedHand: (hand: HandSide) => void;
  setPhotoType: (photoType: PhotoType) => void;
  toggleFlash: () => void;
  recordMeasurement: (resp: MeasureSuccessResponse) => void;
  setHandAdjustments: (
    hand: HandSide,
    next: Partial<Record<FingerName, string>>,
  ) => void;
  resetHand: (hand: HandSide) => void;
  resetAll: () => void;

  isPhotoDone: (hand: HandSide, photoType: PhotoType) => boolean;
  isHandComplete: (hand: HandSide) => boolean;
  getHandMeasurements: (hand: HandSide) => Partial<Record<FingerName, FingerMeasurement>>;
  getLatestRequestId: (hand: HandSide) => string | null;
}

export const useSizingStore = create<SizingState>((set, get) => ({
  consentAccepted: false,
  consentTimestamp: null,
  consentVersion: null,
  selectedHand: 'left',
  photoType: 'fingers',
  flashEnabled: false, // Flash off by default (glare risk)
  captures: { left: {}, right: {} },
  adjustments: { left: {}, right: {} },

  hydrateConsent: async () => {
    try {
      const raw = await AsyncStorage.getItem(CONSENT_STORAGE_KEY);
      if (!raw) {
        return;
      }
      const parsed = JSON.parse(raw) as {
        accepted?: boolean;
        timestamp?: string;
        version?: string;
      };
      if (parsed.accepted && parsed.timestamp && parsed.version) {
        set({
          consentAccepted: true,
          consentTimestamp: parsed.timestamp,
          consentVersion: parsed.version,
        });
      }
    } catch {
      // Ignore storage read failures and require fresh consent
    }
  },

  acceptConsent: async () => {
    const timestamp = new Date().toISOString();
    const version = CONSENT_TEXT_VERSION;
    set({
      consentAccepted: true,
      consentTimestamp: timestamp,
      consentVersion: version,
    });
    try {
      await AsyncStorage.setItem(
        CONSENT_STORAGE_KEY,
        JSON.stringify({ accepted: true, timestamp, version }),
      );
    } catch {
      // In-memory state still allows continuing if storage is unavailable
    }
  },

  setConsentChecked: (checked) => set({ consentAccepted: checked }),

  setSelectedHand: (hand) => set({ selectedHand: hand }),

  setPhotoType: (photoType) => set({ photoType }),

  toggleFlash: () => set((state) => ({ flashEnabled: !state.flashEnabled })),

  recordMeasurement: (resp) =>
    set((state) => {
      const prevHand = state.captures[resp.hand];
      const nextHand: HandCaptureSet = {
        ...prevHand,
        [resp.photo_type]: resp,
      };
      // Clear stale manual adjustments for the fingers just re-measured
      const nextAdjustments = { ...state.adjustments[resp.hand] };
      for (const f of resp.fingers) {
        delete nextAdjustments[f.finger];
      }
      return {
        captures: {
          ...state.captures,
          [resp.hand]: nextHand,
        },
        adjustments: {
          ...state.adjustments,
          [resp.hand]: nextAdjustments,
        },
      };
    }),

  setHandAdjustments: (hand, next) =>
    set((state) => ({
      adjustments: {
        ...state.adjustments,
        [hand]: next,
      },
    })),

  resetHand: (hand) =>
    set((state) => ({
      selectedHand: hand,
      photoType: 'fingers',
      captures: {
        ...state.captures,
        [hand]: {},
      },
      adjustments: {
        ...state.adjustments,
        [hand]: {},
      },
    })),

  resetAll: () =>
    set({
      selectedHand: 'left',
      photoType: 'fingers',
      flashEnabled: false,
      captures: { left: {}, right: {} },
      adjustments: { left: {}, right: {} },
    }),

  isPhotoDone: (hand, photoType) => Boolean(get().captures[hand][photoType]),

  isHandComplete: (hand) => {
    const c = get().captures[hand];
    return Boolean(c.fingers && c.thumb);
  },

  getHandMeasurements: (hand) => {
    const c = get().captures[hand];
    return mergeHandMeasurements(c.fingers, c.thumb);
  },

  getLatestRequestId: (hand) => {
    const c = get().captures[hand];
    return c.fingers?.request_id ?? c.thumb?.request_id ?? null;
  },
}));
