import { type SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement> & { size?: number };

function iconBase(props: IconProps) {
  const { size = 24, ...rest } = props;
  return { width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, ...rest };
}

export function IconChat(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M4 6a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H9l-5 4V6z" />
    </svg>
  );
}

export function IconCode(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <polyline points="8 7 3 12 8 17" />
      <polyline points="16 7 21 12 16 17" />
    </svg>
  );
}

export function IconSend(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M21 3L3 10.5l7.5 3L13.5 21 21 3z" />
    </svg>
  );
}

export function IconHome(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M3 11l9-8 9 8" />
      <path d="M6 10v10h12V10" />
    </svg>
  );
}

export function IconOffline(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M2 8.5a15 15 0 0 1 20 0" />
      <line x1="3" y1="3" x2="21" y2="21" />
    </svg>
  );
}

export function IconPlug(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M9 3v5" />
      <path d="M15 3v5" />
      <path d="M7 8h10v4a5 5 0 0 1-10 0V8z" />
    </svg>
  );
}

export function IconSparkle(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2L12 3z" />
    </svg>
  );
}

export function IconMoon(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
    </svg>
  );
}

export function IconSun(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
    </svg>
  );
}

export function IconWalkieTalkie(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <rect x="7" y="7" width="10" height="14" rx="2" />
      <line x1="15" y1="2" x2="15" y2="7" />
    </svg>
  );
}

export function IconPlus(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <line x1="12" y1="5" x2="12" y2="19" />
      <line x1="5" y1="12" x2="19" y2="12" />
    </svg>
  );
}

export function IconMenu(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <line x1="3" y1="6" x2="21" y2="6" />
      <line x1="3" y1="12" x2="21" y2="12" />
      <line x1="3" y1="18" x2="21" y2="18" />
    </svg>
  );
}

export function IconChevronLeft(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <polyline points="15 18 9 12 15 6" />
    </svg>
  );
}

export function IconSettings(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <circle cx="12" cy="12" r="3" />
      <path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42" />
    </svg>
  );
}

export function IconLogout(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <polyline points="16 17 21 12 16 7" />
      <line x1="21" y1="12" x2="9" y2="12" />
    </svg>
  );
}

export function IconUser(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
      <circle cx="12" cy="7" r="4" />
    </svg>
  );
}

export function IconTrash(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <polyline points="3 6 5 6 21 6" />
      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    </svg>
  );
}

export function IconEdit(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
      <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
    </svg>
  );
}

export function IconPin(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M12 2l2 7h7l-5.5 4 2 7L12 16l-5.5 4 2-7L3 9h7z" />
    </svg>
  );
}

export function IconThumbUp(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3H14z" />
      <path d="M7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3" />
    </svg>
  );
}

export function IconThumbDown(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3H10z" />
      <path d="M17 2h2.67A2.31 2.31 0 0 1 22 4v7a2.31 2.31 0 0 1-2.33 2H17" />
    </svg>
  );
}

export function IconRefresh(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <polyline points="23 4 23 10 17 10" />
      <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10" />
    </svg>
  );
}

export function IconStop(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <rect x="6" y="6" width="12" height="12" rx="2" />
    </svg>
  );
}

export function IconCopy(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <rect x="9" y="9" width="13" height="13" rx="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </svg>
  );
}

export function IconShield(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    </svg>
  );
}

export function IconSearch(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <circle cx="11" cy="11" r="8" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  );
}

export function IconCheck(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <polyline points="20 6 9 17 4 12" />
    </svg>
  );
}

export function IconX(props: IconProps) {
  return (
    <svg {...iconBase(props)}>
      <line x1="18" y1="6" x2="6" y2="18" />
      <line x1="6" y1="6" x2="18" y2="18" />
    </svg>
  );
}
