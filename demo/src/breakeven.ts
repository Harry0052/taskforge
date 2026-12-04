// Exact break-even arithmetic in the browser. Money is held as integer units of 1e-8 USD and the
// per-request review share is the fraction missed/evaluated, so no floating point enters a
// comparison. This mirrors taskforge.cost.solve_crossover; the e2e test checks both agree.

export const UNITS = 100_000_000n; // 1 USD in 1e-8 units

export function toUnits(decimal: string): bigint {
  const [whole = '0', frac = ''] = decimal.split('.');
  const padded = (frac + '00000000').slice(0, 8);
  return BigInt(whole) * UNITS + BigInt(padded);
}

export function unitsToNumber(units: bigint): number {
  return Number(units) / Number(UNITS);
}

export type Party = {
  fixed: bigint; // units
  inference: bigint; // units per request
  missed: bigint; // evaluation rows that were not auto-scored (review needed)
};

export type Outcome =
  | { kind: 'already_cheaper' }
  | { kind: 'never' }
  | { kind: 'low_volume_only' }
  | { kind: 'finite'; equality: bigint | null; firstStrictSaving: bigint };

/** Per-request cost x evaluated, in units: inference*d + missed*review. */
function scaledVariable(party: Party, review: bigint, evaluated: bigint): bigint {
  return party.inference * evaluated + party.missed * review;
}

export function solve(general: Party, specialist: Party, review: bigint, evaluated: bigint): Outcome {
  const saving = scaledVariable(general, review, evaluated) - scaledVariable(specialist, review, evaluated);
  const extraFixed = (specialist.fixed - general.fixed) * evaluated;
  if (saving > 0n && extraFixed <= 0n) return { kind: 'already_cheaper' };
  if (saving <= 0n && extraFixed >= 0n) return { kind: 'never' };
  if (saving <= 0n && extraFixed < 0n) return { kind: 'low_volume_only' };
  const quotient = extraFixed / saving;
  const exact = quotient * saving === extraFixed;
  return {
    kind: 'finite',
    equality: exact ? quotient : null,
    firstStrictSaving: quotient + 1n,
  };
}

/** Total cost in USD (as a number, for display and charts only). */
export function totalUsd(party: Party, review: bigint, evaluated: bigint, requests: number): number {
  const perRequest = Number(scaledVariable(party, review, evaluated)) / Number(evaluated) / Number(UNITS);
  return unitsToNumber(party.fixed) + perRequest * requests;
}
