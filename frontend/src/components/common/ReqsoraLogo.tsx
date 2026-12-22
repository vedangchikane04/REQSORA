import { useId } from "react";
import { cn } from "@/lib/utils";

export type LogoTone = "dark" | "light" | "mono-light" | "mono-dark";
export type LogoVariant = "primary" | "icon" | "sidebar" | "auth";

/**
 * Aerodynamic folded-ribbon REQSORA R-mark in indigo-to-sky-blue gradient (or monochrome/light tones).
 */
export function ReqsoraMark({
  className = "h-8 w-8",
  tone = "dark",
}: {
  className?: string;
  tone?: LogoTone;
}) {
  const uid = useId().replace(/:/g, "");
  const isMonoLight = tone === "mono-light";
  const isMonoDark = tone === "mono-dark";
  const isMono = isMonoLight || isMonoDark;
  const monoFill = isMonoLight ? "#FFFFFF" : "#0F172A";

  const leftStops =
    tone === "light"
      ? { start: "#5B3DF5", mid: "#3B6FF5", crease: "#1D44B8" }
      : { start: "#7A52FF", mid: "#4979FF", crease: "#1E3F9E" };

  const upperStops =
    tone === "light"
      ? { start: "#4E68F5", mid: "#2F84F8", end: "#4AAFFF" }
      : { start: "#6378FF", mid: "#3F92FF", end: "#6CC5FF" };

  const legStops =
    tone === "light"
      ? { start: "#255BE6", end: "#44A4FF" }
      : { start: "#2B69F6", end: "#5BB6FF" };

  const leftId = `reqsora-left-${uid}`;
  const upperId = `reqsora-upper-${uid}`;
  const legId = `reqsora-leg-${uid}`;
  const creaseId = `reqsora-crease-${uid}`;

  return (
    <svg
      viewBox="0 0 44 38"
      fill="none"
      aria-hidden="true"
      className={cn("shrink-0", className)}
    >
      {!isMono && (
        <defs>
          <linearGradient id={leftId} x1="4" y1="33" x2="22" y2="18" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={leftStops.start} />
            <stop offset="62%" stopColor={leftStops.mid} />
            <stop offset="100%" stopColor={leftStops.crease} />
          </linearGradient>
          <linearGradient id={upperId} x1="6.5" y1="6" x2="35.5" y2="21" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={upperStops.start} />
            <stop offset="52%" stopColor={upperStops.mid} />
            <stop offset="100%" stopColor={upperStops.end} />
          </linearGradient>
          <linearGradient id={legId} x1="17" y1="19" x2="36" y2="33" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={legStops.start} />
            <stop offset="100%" stopColor={legStops.end} />
          </linearGradient>
          <linearGradient id={creaseId} x1="14" y1="18" x2="26" y2="29" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#081442" stopOpacity="0.55" />
            <stop offset="100%" stopColor="#081442" stopOpacity="0" />
          </linearGradient>
        </defs>
      )}

      {/* Back Lower-Left Ascending Ribbon */}
      <path
        d="M3.5 33L15.1 19.2C15.8 18.4 16.7 18.1 17.8 18.1H24.6L21.3 23.6L12.6 33H3.5Z"
        fill={isMono ? monoFill : `url(#${leftId})`}
        fillOpacity={isMono ? 0.78 : 1}
      />

      {/* Subtle shadow cast behind overlapping front descender ribbon */}
      {!isMono && (
        <path
          d="M15.8 18.3L24.5 18.3L21.3 23.6L19.6 25.4L15.8 18.3Z"
          fill={`url(#${creaseId})`}
        />
      )}

      {/* Front Upper Wing & Rounded R Loop */}
      <path
        d="M6.5 5.4H25.2C31.7 5.4 35.6 9.1 35.6 14.3C35.6 18.3 33.1 21.2 28.7 22.1L25.4 22.8H18.4L16.2 18.1H23.2C26.4 18.1 27.9 16.5 27.9 14.6C27.9 12.7 26.4 11.2 23.2 11.2H12.5L6.5 5.4Z"
        fill={isMono ? monoFill : `url(#${upperId})`}
      />

      {/* Front Lower-Right Descending Ribbon */}
      <path
        d="M16.2 18.1H25.4L28.7 22.1L37.6 33H28.1L16.2 18.1Z"
        fill={isMono ? monoFill : `url(#${legId})`}
      />
    </svg>
  );
}

/**
 * Official REQSORA horizontal logo pairing the folded-ribbon R mark with the Michroma extended wordmark.
 */
export function ReqsoraLogo({
  variant = "primary",
  tone = "dark",
  markClassName,
  textClassName,
  className,
}: {
  variant?: LogoVariant;
  tone?: LogoTone;
  markClassName?: string;
  textClassName?: string;
  className?: string;
}) {
  const sizeMap: Record<LogoVariant, { mark: string; text: string }> = {
    primary: { mark: "h-8 w-9", text: "text-[15px]" },
    icon: { mark: "h-8 w-9", text: "" },
    sidebar: { mark: "h-7 w-8", text: "text-[13px]" },
    auth: { mark: "h-10 w-11", text: "text-lg" },
  };
  const defaults = sizeMap[variant];
  const wordmarkColor =
    tone === "light" || tone === "mono-dark" ? "text-slate-950" : "text-white";

  if (variant === "icon") {
    return <ReqsoraMark className={cn(defaults.mark, markClassName)} tone={tone} />;
  }

  return (
    <span className={cn("inline-flex items-center gap-3", className)}>
      <ReqsoraMark className={cn(defaults.mark, markClassName)} tone={tone} />
      <span
        className={cn(
          "font-brand uppercase tracking-[0.14em] leading-none",
          defaults.text,
          wordmarkColor,
          textClassName
        )}
      >
        REQSORA
      </span>
    </span>
  );
}
