// Simple line icons drawn inline (no icon font, nothing loaded from the network).
import { ReactNode } from "react";

function Svg({ children, size = 20 }: { children: ReactNode; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
  );
}

export const IconHome = (p: { size?: number }) => <Svg {...p}><path d="M3 11l9-7 9 7" /><path d="M5 10v10h5v-6h4v6h5V10" /></Svg>;
export const IconDrawing = (p: { size?: number }) => (
  <Svg {...p}><rect x="3" y="3" width="18" height="18" rx="1.5" /><path d="M3 9h18M9 9v12M15 9v12M9 15h6" /></Svg>
);
export const IconFan = (p: { size?: number }) => (
  <Svg {...p}><circle cx="12" cy="12" r="1.8" /><path d="M12 10.2C11 6 12.5 3 15 3.5c2 .4 1.5 4-3 6.7" />
    <path d="M13.6 13c4.1 1.3 5.9 4.1 4.2 6-1.4 1.5-4.4-.7-5-5.3" /><path d="M10.4 13c-3 3.1-6.3 3.3-7 .9-.6-2 2.9-3.4 7-1.6" /></Svg>
);
export const IconList = (p: { size?: number }) => (
  <Svg {...p}><path d="M9 6h11M9 12h11M9 18h11" /><circle cx="4.5" cy="6" r="1" /><circle cx="4.5" cy="12" r="1" /><circle cx="4.5" cy="18" r="1" /></Svg>
);
export const IconCalc = (p: { size?: number }) => (
  <Svg {...p}><rect x="5" y="2.5" width="14" height="19" rx="2" /><path d="M8 6.5h8v3H8z" />
    <path d="M8.5 13h.01M12 13h.01M15.5 13h.01M8.5 16.5h.01M12 16.5h.01M15.5 16.5h.01" strokeWidth="2.6" /></Svg>
);
export const IconGear = (p: { size?: number }) => (
  <Svg {...p}><circle cx="12" cy="12" r="3" />
    <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" /></Svg>
);
export const IconClock = (p: { size?: number }) => <Svg {...p}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></Svg>;
export const IconChart = (p: { size?: number }) => <Svg {...p}><path d="M5 20V10M10 20V4M15 20v-7M20 20v-4" /></Svg>;
export const IconInbox = (p: { size?: number }) => (
  <Svg {...p}><path d="M3 13l3-8h12l3 8v6H3z" /><path d="M3 13h5l1 3h6l1-3h5" /></Svg>
);
export const IconChat = (p: { size?: number }) => (
  <Svg {...p}><path d="M4 5h16v11H9l-5 4z" /><path d="M8 9h8M8 12h5" /></Svg>
);
export const IconArrow = (p: { size?: number }) => <Svg {...p}><path d="M5 12h14M13 6l6 6-6 6" /></Svg>;

export const GROUP_ICONS: Record<string, (p: { size?: number }) => ReactNode> = {
  home: IconHome, uc1a: IconDrawing, uc1b: IconFan, uc2: IconList, uc3: IconCalc, uc4: IconInbox, uc5: IconChat, admin: IconGear,
};
