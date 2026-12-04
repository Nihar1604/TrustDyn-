import React from "react";

// Standard SVG wrapper supporting sizing and custom colors
function SvgWrapper({ size = 16, className = "", color = "currentColor", style = {}, children, ...props }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke={color}
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`svg-icon ${className}`.trim()}
      style={{ display: "inline-block", verticalAlign: "middle", flexShrink: 0, ...style }}
      aria-hidden="true"
      {...props}
    >
      {children}
    </svg>
  );
}

export function DashboardIcon(props) {
  return (
    <SvgWrapper {...props}>
      <rect x="3" y="3" width="7" height="9" rx="1" />
      <rect x="14" y="3" width="7" height="5" rx="1" />
      <rect x="14" y="12" width="7" height="9" rx="1" />
      <rect x="3" y="16" width="7" height="5" rx="1" />
    </SvgWrapper>
  );
}

export function BotIcon(props) {
  return (
    <SvgWrapper {...props}>
      <rect x="3" y="11" width="18" height="10" rx="2" />
      <circle cx="12" cy="5" r="2" />
      <path d="M12 7v4" />
      <line x1="8" y1="16" x2="8.01" y2="16" />
      <line x1="16" y1="16" x2="16.01" y2="16" />
    </SvgWrapper>
  );
}

export function CpuIcon(props) {
  return (
    <SvgWrapper {...props}>
      <rect x="4" y="4" width="16" height="16" rx="2" />
      <rect x="9" y="9" width="6" height="6" />
      <path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3" />
    </SvgWrapper>
  );
}

export function WorkflowIcon(props) {
  return (
    <SvgWrapper {...props}>
      <rect x="3" y="3" width="6" height="6" rx="1" />
      <rect x="15" y="3" width="6" height="6" rx="1" />
      <rect x="9" y="15" width="6" height="6" rx="1" />
      <path d="M6 9v3a3 3 0 0 0 3 3h3" />
      <path d="M18 9v3a3 3 0 0 1-3 3" />
    </SvgWrapper>
  );
}

export function ShieldIcon(props) {
  return (
    <SvgWrapper {...props}>
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    </SvgWrapper>
  );
}

export function ShieldCheckIcon(props) {
  return (
    <SvgWrapper {...props}>
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
      <path d="m9 12 2 2 4-4" />
    </SvgWrapper>
  );
}

export function ShieldAlertIcon(props) {
  return (
    <SvgWrapper {...props}>
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
      <line x1="12" y1="8" x2="12" y2="12" />
      <line x1="12" y1="16" x2="12.01" y2="16" />
    </SvgWrapper>
  );
}

export function ActivityIcon(props) {
  return (
    <SvgWrapper {...props}>
      <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
    </SvgWrapper>
  );
}

export function FlaskIcon(props) {
  return (
    <SvgWrapper {...props}>
      <path d="M10 2v7.31L4.69 19.3A2 2 0 0 0 6.42 22h11.16a2 2 0 0 0 1.73-2.7L14 9.31V2" />
      <line x1="8.5" y1="2" x2="15.5" y2="2" />
      <path d="M8.5 14h7" />
    </SvgWrapper>
  );
}

export function RefreshCwIcon(props) {
  return (
    <SvgWrapper {...props}>
      <path d="M3 12a9 9 0 0 1 15-6.7L21 8" />
      <path d="M21 3v5h-5" />
      <path d="M21 12a9 9 0 0 1-15 6.7L3 16" />
      <path d="M3 21v-5h5" />
    </SvgWrapper>
  );
}

export function CheckCircleIcon(props) {
  return (
    <SvgWrapper {...props}>
      <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
      <polyline points="22 4 12 14.01 9 11.01" />
    </SvgWrapper>
  );
}

export function AlertTriangleIcon(props) {
  return (
    <SvgWrapper {...props}>
      <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z" />
      <line x1="12" y1="9" x2="12" y2="13" />
      <line x1="12" y1="17" x2="12.01" y2="17" />
    </SvgWrapper>
  );
}

export function AlertCircleIcon(props) {
  return (
    <SvgWrapper {...props}>
      <circle cx="12" cy="12" r="10" />
      <line x1="12" y1="8" x2="12" y2="12" />
      <line x1="12" y1="16" x2="12.01" y2="16" />
    </SvgWrapper>
  );
}

export function XCircleIcon(props) {
  return (
    <SvgWrapper {...props}>
      <circle cx="12" cy="12" r="10" />
      <line x1="15" y1="9" x2="9" y2="15" />
      <line x1="9" y1="9" x2="15" y2="15" />
    </SvgWrapper>
  );
}

export function CloseIcon(props) {
  return (
    <SvgWrapper {...props}>
      <line x1="18" y1="6" x2="6" y2="18" />
      <line x1="6" y1="6" x2="18" y2="18" />
    </SvgWrapper>
  );
}

export function PlayIcon(props) {
  return (
    <SvgWrapper {...props}>
      <polygon points="5 3 19 12 5 21 5 3" fill="currentColor" stroke="none" />
    </SvgWrapper>
  );
}

export function InfoIcon(props) {
  return (
    <SvgWrapper {...props}>
      <circle cx="12" cy="12" r="10" />
      <line x1="12" y1="16" x2="12" y2="12" />
      <line x1="12" y1="8" x2="12.01" y2="8" />
    </SvgWrapper>
  );
}

export function SearchIcon(props) {
  return (
    <SvgWrapper {...props}>
      <circle cx="11" cy="11" r="8" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </SvgWrapper>
  );
}

export function EyeIcon(props) {
  return (
    <SvgWrapper {...props}>
      <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" />
      <circle cx="12" cy="12" r="3" />
    </SvgWrapper>
  );
}

export function DatabaseIcon(props) {
  return (
    <SvgWrapper {...props}>
      <ellipse cx="12" cy="5" rx="9" ry="3" />
      <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3" />
      <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5" />
    </SvgWrapper>
  );
}

export function ScaleIcon(props) {
  return (
    <SvgWrapper {...props}>
      <path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z" />
      <path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z" />
      <path d="M7 21h10" />
      <path d="M12 3v18" />
      <path d="M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2" />
    </SvgWrapper>
  );
}

export function ZapIcon(props) {
  return (
    <SvgWrapper {...props}>
      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
    </SvgWrapper>
  );
}

export function ClockIcon(props) {
  return (
    <SvgWrapper {...props}>
      <circle cx="12" cy="12" r="10" />
      <polyline points="12 6 12 12 16 14" />
    </SvgWrapper>
  );
}

export function RadioIcon(props) {
  return (
    <SvgWrapper {...props}>
      <circle cx="12" cy="12" r="2" />
      <path d="M16.24 7.76a6 6 0 0 1 0 8.49m-8.48-.01a6 6 0 0 1 0-8.49m11.31-2.82a10 10 0 0 1 0 14.14m-14.14 0a10 10 0 0 1 0-14.14" />
    </SvgWrapper>
  );
}

export function LogoIcon(props) {
  return (
    <SvgWrapper {...props} viewBox="0 0 24 24" fill="none">
      <path
        d="M12 2L3 7v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V7l-9-5z"
        stroke="url(#trustdyn-grad)"
        strokeWidth="2"
      />
      <circle cx="12" cy="12" r="3" fill="url(#trustdyn-grad)" stroke="none" />
      <path d="M12 9V7M12 17v-2M9 12H7M17 12h-2" stroke="url(#trustdyn-grad)" strokeWidth="1.5" />
      <defs>
        <linearGradient id="trustdyn-grad" x1="3" y1="2" x2="21" y2="22" gradientUnits="userSpaceOnUse">
          <stop stopColor="#38bdf8" />
          <stop offset="1" stopColor="#6366f1" />
        </linearGradient>
      </defs>
    </SvgWrapper>
  );
}

export function CopyIcon(props) {
  return (
    <SvgWrapper {...props}>
      <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </SvgWrapper>
  );
}

export function CheckIcon(props) {
  return (
    <SvgWrapper {...props}>
      <polyline points="20 6 9 17 4 12" />
    </SvgWrapper>
  );
}
