import type { SweepOut } from "../client";

/** What the owner sees after "Check GitHub now": the first error, else the new items. */
export function sweepMessage(result: SweepOut): string {
  const [firstError] = result.errors;
  if (firstError !== undefined) {
    return firstError;
  }
  return `${result.new_items} new items`;
}
