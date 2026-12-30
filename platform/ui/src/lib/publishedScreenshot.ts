import type { Repository } from "../client";

/** What follows `<repository>/blob/` in an address `e2e/publish.sh` prints; the server's `note_images` accepts the same. */
const SCREENSHOT = /^[0-9a-f]+\/[a-z0-9-]+\/(?:before|after)\/[A-Za-z0-9_.-]+\.png\?raw=true$/;

/** Whether `address` is a screenshot published to the visual record of `repository`. */
export function isPublishedScreenshot(address: string, repository: Repository): boolean {
  const blobs = `${repository.url}/blob/`;
  return address.startsWith(blobs) && SCREENSHOT.test(address.slice(blobs.length));
}
