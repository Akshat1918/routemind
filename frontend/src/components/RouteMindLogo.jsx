/**
 * Custom geometric brand logo mark for RouteMind:
 * Deep forest-teal emblem featuring a subtle globe meridian, a crimson blocked hub,
 * and a luminous mint-teal autonomous reroute arc leading to a warm gold destination node.
 */
export default function RouteMindLogo({ size = 36, className = '' }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 ${className}`}
      aria-label="RouteMind logo"
      role="img"
    >
      <defs>
        <linearGradient id="rmLogoBg" x1="6" y1="6" x2="58" y2="58" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#144540" />
          <stop offset="100%" stopColor="#09211F" />
        </linearGradient>
        <linearGradient id="rmLogoArc" x1="14" y1="45" x2="50" y2="18" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#2DD4BF" />
          <stop offset="65%" stopColor="#5EEAD4" />
          <stop offset="100%" stopColor="#FBBF24" />
        </linearGradient>
      </defs>

      {/* Rounded Emblem Base */}
      <rect x="2" y="2" width="60" height="60" rx="16" fill="url(#rmLogoBg)" />
      <rect x="2.75" y="2.75" width="58.5" height="58.5" rx="15.25" stroke="#5EEAD4" strokeOpacity="0.32" strokeWidth="1.5" />

      {/* Subtle Globe Longitude & Latitude Frame */}
      <circle cx="32" cy="32" r="20" stroke="#5EEAD4" strokeOpacity="0.2" strokeWidth="1.5" />
      <ellipse cx="32" cy="32" rx="10" ry="20" stroke="#5EEAD4" strokeOpacity="0.16" strokeWidth="1.2" />
      <path d="M13 32H51" stroke="#5EEAD4" strokeOpacity="0.16" strokeWidth="1.2" strokeLinecap="round" />

      {/* Blocked Direct Line (subtle dashed rose path) */}
      <path
        d="M17 44L31 35"
        stroke="#FB7185"
        strokeOpacity="0.65"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeDasharray="3 4"
      />

      {/* Autonomous Mint→Gold Reroute Arc */}
      <path
        d="M16 44C16 25 29 14 48 18"
        stroke="url(#rmLogoArc)"
        strokeWidth="4.2"
        strokeLinecap="round"
      />

      {/* Disrupted Hub Node (crimson beacon) */}
      <circle cx="32" cy="34" r="5" fill="#FB7185" fillOpacity="0.25" />
      <circle cx="32" cy="34" r="2.9" fill="#FB7185" stroke="#0B2422" strokeWidth="1.2" />

      {/* Origin Port Node (mint) */}
      <circle cx="16" cy="44" r="4" fill="#2DD4BF" stroke="#0B2422" strokeWidth="1.6" />

      {/* Destination Waypoint Node (amber gold) */}
      <circle cx="48" cy="18" r="4.6" fill="#FBBF24" stroke="#0B2422" strokeWidth="1.6" />
      <circle cx="48" cy="18" r="1.6" fill="#0B2422" />
    </svg>
  );
}
