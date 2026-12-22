import type { SVGProps } from "react";

export function GitHubMark({ className = "h-5 w-5", ...props }: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" className={className} {...props}>
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"
      />
    </svg>
  );
}

export function JiraMark({ className = "h-5 w-5", ...props }: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true" className={className} {...props}>
      <path
        d="M11.53 2c0 2.72 2.2 4.92 4.92 4.92h2.01v1.96c0 2.72 2.21 4.92 4.93 4.92V3.26A1.26 1.26 0 0022.13 2H11.53z"
        fill="#2684FF"
      />
      <path
        d="M6.76 6.83c0 2.72 2.2 4.92 4.92 4.92h2.01v1.96c0 2.72 2.21 4.92 4.93 4.92V8.09a1.26 1.26 0 00-1.26-1.26H6.76z"
        fill="#0052CC"
      />
      <path
        d="M2 11.67c0 2.72 2.2 4.92 4.92 4.92h2.01v1.96c0 2.72 2.21 4.92 4.93 4.92V12.93a1.26 1.26 0 00-1.26-1.26H2z"
        fill="#2684FF"
        opacity="0.85"
      />
    </svg>
  );
}

export function SlackMark({ className = "h-5 w-5", ...props }: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true" className={className} {...props}>
      <path d="M5.5 14.5a2 2 0 11-2-2h2v2zm1 0a2 2 0 114 0v5a2 2 0 11-4 0v-5z" fill="#E01E5A" />
      <path d="M9.5 5.5a2 2 0 112-2v2h-2zm0 1a2 2 0 110 4h-5a2 2 0 110-4h5z" fill="#36C5F0" />
      <path d="M18.5 9.5a2 2 0 112 2h-2v-2zm-1 0a2 2 0 11-4 0v-5a2 2 0 114 0v5z" fill="#2EB67D" />
      <path d="M14.5 18.5a2 2 0 11-2 2v-2h2zm0-1a2 2 0 110-4h5a2 2 0 110 4h-5z" fill="#ECB22E" />
    </svg>
  );
}

export function GoogleDriveMark({ className = "h-5 w-5", ...props }: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true" className={className} {...props}>
      <path d="M8.5 3.5h7l6 10.4-3.5 6.1h-7l6-10.4-8.5-6.1z" fill="#FFBA00" />
      <path d="M2.5 13.9L8.5 3.5l3.5 6-6 10.5-3.5-6.1z" fill="#00AC47" />
      <path d="M6 20l3.5-6.1h12L18 20H6z" fill="#2684FC" />
    </svg>
  );
}
