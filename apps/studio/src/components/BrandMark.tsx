interface BrandMarkProps {
  size?: number;
  className?: string;
}

/** Minimal geometric open-folio mark aligned with docs/assets/mark.svg. */
export function BrandMark({ size = 26, className = "" }: BrandMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`brand-mark-svg ${className}`.trim()}
      aria-hidden="true"
    >
      <rect width="64" height="64" rx="15" fill="#111318" />
      <path d="M13 18.5L30 15V46.5L13 43V18.5Z" fill="#ffffff" />
      <path d="M34 19.5L51 16V47.5L34 44V19.5Z" fill="#cbd2dc" />
      <circle cx="32" cy="12" r="3" fill="#2558d4" />
    </svg>
  );
}
