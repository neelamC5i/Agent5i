/**
 * NoiseTexture - SVG-based noise overlay for Apple-style texture
 * Creates a subtle 5-10% opacity noise pattern for premium backgrounds
 */
export function NoiseTexture() {
  return (
    <svg 
      className="absolute inset-0 w-full h-full opacity-[0.07] pointer-events-none"
      aria-hidden="true"
    >
      <filter id="noise">
        <feTurbulence 
          type="fractalNoise" 
          baseFrequency="0.9" 
          numOctaves="4" 
          stitchTiles="stitch"
        />
      </filter>
      <rect width="100%" height="100%" filter="url(#noise)" />
    </svg>
  );
}
