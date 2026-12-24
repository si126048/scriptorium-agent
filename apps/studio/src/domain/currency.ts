const CURRENCY_SYMBOLS: Record<string, string> = {
  CNY: "¥",
  USD: "$",
  EUR: "€",
};

function formatScaledAmount(micros: number): string {
  const negative = micros < 0;
  const absMicros = Math.abs(micros);
  const whole = Math.floor(absMicros / 1_000_000);
  const remainder = absMicros % 1_000_000;

  let fraction = "";
  if (remainder === 0) {
    fraction = "00";
  } else {
    const padded = remainder.toString().padStart(6, "0");
    // Keep at least 2 decimal places, trim trailing zeros beyond 2, cap at 4 digits.
    const trimmed = padded.replace(/0+$/, "");
    const len = Math.min(Math.max(trimmed.length, 2), 4);
    fraction = padded.slice(0, len);
  }

  return `${negative ? "-" : ""}${whole}.${fraction}`;
}

/**
 * Formats an amount stored in millionths of a currency unit.
 * - null means unknown (never coerced to zero).
 * - 0 is formatted explicitly as zero.
 * - Missing currency never guesses a symbol.
 */
export function formatMicros(
  micros: number | null,
  currency: string | null,
  nullLabel: string
): string {
  if (micros === null) {
    return nullLabel;
  }

  const amount = formatScaledAmount(micros);
  if (currency === null || currency.trim().length === 0) {
    return `${amount}（币种未指定）`;
  }

  const code = currency.trim().toUpperCase();
  const symbol = CURRENCY_SYMBOLS[code];
  if (symbol) {
    return `${symbol}${amount}`;
  }

  return `${code} ${amount}`;
}
