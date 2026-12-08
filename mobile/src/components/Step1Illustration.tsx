import Svg, { Line, Path, Rect, Text as SvgText } from 'react-native-svg';
import { Colors } from '../theme/tokens';

export function Step1Illustration() {
  return (
    <Svg
      width="100%"
      height={162}
      viewBox="0 0 320 162"
      accessibilityLabel="Reference Nepali Rs 5 note beside hand diagram"
    >
      {/* Organic blush backdrop blob */}
      <Path
        d="M24 88 C20 44, 70 22, 134 26 C192 30, 232 16, 272 34 C306 50, 308 112, 274 134 C236 156, 174 140, 114 146 C62 152, 28 128, 24 88 Z"
        fill={Colors.mistBlue}
      />

      {/* Sparkle & accent ticks */}
      <Path
        d="M20 42 L22 36 L24 42 L30 44 L24 46 L22 52 L20 46 L14 44 Z"
        fill={Colors.blushBlob}
      />
      <Line x1={276} y1={24} x2={284} y2={16} stroke={Colors.primary} strokeWidth={1.6} strokeLinecap="round" />
      <Line x1={284} y1={34} x2={294} y2={30} stroke={Colors.primary} strokeWidth={1.6} strokeLinecap="round" />
      <Line x1={284} y1={46} x2={292} y2={52} stroke={Colors.primary} strokeWidth={1.6} strokeLinecap="round" />

      {/* Hand outline with rose-blush nails */}
      <Path
        d="M92 146 L92 102 L75 88 C70 84 75 76 82 80 L94 90 L94 42 C94 35 104 35 104 42 L104 78 L109 78 L109 27 C109 20 120 20 120 27 L120 77 L125 77 L125 31 C125 24 136 24 136 31 L136 80 L141 80 L141 47 C141 40 151 40 151 47 L151 102 C151 122 141 134 137 146 Z"
        fill={Colors.surface}
        stroke={Colors.nailStroke}
        strokeWidth={1.6}
        strokeLinejoin="round"
      />
      <Rect x={96} y={40} width={6} height={9} rx={3} fill={Colors.nailFill} stroke={Colors.nailStroke} strokeWidth={0.9} />
      <Rect x={111} y={25} width={7} height={10} rx={3.5} fill={Colors.nailFill} stroke={Colors.nailStroke} strokeWidth={0.9} />
      <Rect x={127} y={29} width={7} height={10} rx={3.5} fill={Colors.nailFill} stroke={Colors.nailStroke} strokeWidth={0.9} />
      <Rect x={143} y={45} width={6} height={9} rx={3} fill={Colors.nailFill} stroke={Colors.nailStroke} strokeWidth={0.9} />

      {/* Reference Nepali Rs 5 note */}
      <Rect
        x={198}
        y={40}
        width={74}
        height={96}
        rx={10}
        fill={Colors.surface}
        stroke={Colors.dustyBlue}
        strokeWidth={1.6}
        strokeDasharray="4 3"
      />
      <Rect
        x={208}
        y={50}
        width={22}
        height={16}
        rx={3}
        fill={Colors.mistBlue}
        stroke={Colors.dustyBlue}
        strokeWidth={1.1}
      />
      <Line x1={210} y1={78} x2={260} y2={78} stroke={Colors.border} strokeWidth={1.2} />
      <SvgText x={235} y={98} fontSize="7.5" fontWeight="600" fill={Colors.primary} textAnchor="middle">
        REFERENCE
      </SvgText>
      <SvgText x={235} y={109} fontSize="7.5" fontWeight="600" fill={Colors.primary} textAnchor="middle">
        Rs 5 NOTE
      </SvgText>
    </Svg>
  );
}
