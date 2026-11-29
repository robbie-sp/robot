import { describe, expect, it } from "vitest";
import html from "../index.html?raw";
import icon192 from "../public/icon-192.png?inline";
import icon512 from "../public/icon-512.png?inline";
import manifestText from "../public/manifest.webmanifest?raw";

type Icon = { src: string; sizes: string };
const manifest = JSON.parse(manifestText) as {
  name: string;
  short_name: string;
  start_url: string;
  display: string;
  icons: Icon[];
};
const shipped: Record<string, string> = { "icon-192.png": icon192, "icon-512.png": icon512 };

/** The width and height in a PNG data URL's IHDR chunk. */
function pngSize(dataUrl: string): string {
  const bytes = Uint8Array.from(atob(dataUrl.split(",")[1] ?? ""), (c) => c.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  expect(String.fromCharCode(...bytes.subarray(1, 4))).toBe("PNG");
  return `${view.getUint32(16)}x${view.getUint32(20)}`;
}

describe("the UI can be installed as an app", () => {
  it("links its manifest from index.html", () => {
    expect(html).toContain('<link rel="manifest" href="/manifest.webmanifest"');
  });

  it("declares what Chromium browsers require to offer Install", () => {
    expect(manifest.name).toBeTruthy();
    expect(manifest.short_name).toBeTruthy();
    expect(manifest.start_url).toBe("/");
    expect(manifest.display).toBe("standalone");
    expect(manifest.icons.map((icon) => icon.sizes)).toEqual(
      expect.arrayContaining(["192x192", "512x512"]),
    );
  });

  it("ships each icon the manifest names, at its declared size", () => {
    for (const icon of manifest.icons) {
      const dataUrl = shipped[icon.src];
      expect(dataUrl, `${icon.src} is not shipped`).toBeDefined();
      expect(pngSize(dataUrl ?? "")).toBe(icon.sizes);
    }
  });
});
