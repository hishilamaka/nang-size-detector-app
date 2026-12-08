import Svg, { G, Path, Rect, Text as SvgText } from 'react-native-svg';
import type { HandSide, PhotoType } from '../api/types';
import { Colors } from '../theme/tokens';

interface CameraGuideOverlayProps {
  hand: HandSide;
  photoType: PhotoType;
}

export function CameraGuideOverlay({ hand, photoType }: CameraGuideOverlayProps) {
  // Base geometry is Left Hand (hand/thumb on the left, Rs 5 note on the right).
  // Mirror horizontally for Right Hand (hand/thumb on the right, Rs 5 note on the left).
  const mirrorTransform = hand === 'right' ? 'translate(320, 0) scale(-1, 1)' : undefined;
  const noteCenterX = hand === 'right' ? 78 : 242;

  return (
    <Svg
      width="100%"
      height="100%"
      viewBox="0 0 320 400"
      pointerEvents="none"
      accessibilityElementsHidden
    >
      {/* Viewfinder corner brackets */}
      <Path d="M16 42 L16 18 L40 18" fill="none" stroke={Colors.surface} strokeWidth={2.5} strokeLinecap="round" />
      <Path d="M280 18 L304 18 L304 42" fill="none" stroke={Colors.surface} strokeWidth={2.5} strokeLinecap="round" />
      <Path d="M16 358 L16 382 L40 382" fill="none" stroke={Colors.surface} strokeWidth={2.5} strokeLinecap="round" />
      <Path d="M280 382 L304 382 L304 358" fill="none" stroke={Colors.surface} strokeWidth={2.5} strokeLinecap="round" />

      <G transform={mirrorTransform}>
        {/* Reference Rs 5 note outline (right for Left Hand, left for Right Hand) */}
        <Rect
          x={194}
          y={128}
          width={96}
          height={164}
          rx={10}
          fill={Colors.guideFill}
          stroke={Colors.surface}
          strokeWidth={2}
          strokeDasharray="6 4"
        />
        <Rect
          x={206}
          y={142}
          width={22}
          height={16}
          rx={3}
          fill="none"
          stroke={Colors.surface}
          strokeWidth={1.3}
        />

        {photoType === 'fingers' ? (
          <G>
            {/* 4-finger dorsal outline (Left Hand: pinky on outer left -> index on inner right) */}
            <Path
              d="M 52 382 L 46 314 C 42 288 42 260 44 236 L 31 172 C 29 156 47 152 51 168 L 63 224 L 68 223 L 61 130 C 59 112 79 110 81 128 L 87 212 L 93 211 L 91 108 C 91 90 111 90 111 108 L 114 212 L 120 214 L 126 130 C 128 112 148 114 146 132 L 138 232 C 144 268 142 308 134 342 L 132 382"
              fill={Colors.guideFill}
              stroke={Colors.surface}
              strokeWidth={2.2}
              strokeDasharray="6 4"
              strokeLinejoin="round"
            />
            {/* Highlighted fingertip nail plates (pinky, ring, middle, index) */}
            <Rect
              x={35}
              y={162}
              width={10}
              height={13}
              rx={5}
              transform="rotate(-11 40 168)"
              fill={Colors.nailFill}
              fillOpacity={0.78}
              stroke={Colors.surface}
              strokeWidth={1.2}
            />
            <Rect
              x={65}
              y={120}
              width={11}
              height={15}
              rx={5.5}
              transform="rotate(-5 70 127)"
              fill={Colors.nailFill}
              fillOpacity={0.78}
              stroke={Colors.surface}
              strokeWidth={1.2}
            />
            <Rect
              x={95.5}
              y={100}
              width={11}
              height={16}
              rx={5.5}
              fill={Colors.nailFill}
              fillOpacity={0.78}
              stroke={Colors.surface}
              strokeWidth={1.2}
            />
            <Rect
              x={130.5}
              y={122}
              width={11}
              height={15}
              rx={5.5}
              transform="rotate(5 136 129)"
              fill={Colors.nailFill}
              fillOpacity={0.78}
              stroke={Colors.surface}
              strokeWidth={1.2}
            />
          </G>
        ) : (
          <G>
            {/* Thumb-only guide outline (left for Left Hand, right for Right Hand) */}
            <Path
              d="M66 370 L66 220 C66 184 120 184 120 220 L120 370"
              fill={Colors.guideFill}
              stroke={Colors.surface}
              strokeWidth={2.4}
              strokeDasharray="6 4"
              strokeLinejoin="round"
            />
            <Rect
              x={78}
              y={196}
              width={30}
              height={34}
              rx={12}
              fill={Colors.nailFill}
              fillOpacity={0.78}
              stroke={Colors.surface}
              strokeWidth={1.4}
            />
          </G>
        )}
      </G>

      {/* Un-mirrored note label */}
      <SvgText x={noteCenterX} y={206} fontSize="10" fontWeight="700" fill={Colors.surface} textAnchor="middle">
        REFERENCE
      </SvgText>
      <SvgText x={noteCenterX} y={220} fontSize="10" fontWeight="700" fill={Colors.surface} textAnchor="middle">
        Rs 5 NOTE
      </SvgText>
    </Svg>
  );
}
