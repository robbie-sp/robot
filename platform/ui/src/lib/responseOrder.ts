/** Which responses of overlapping requests for one thing are still worth showing. */
export function responseOrder() {
  let issued = 0;
  /** The newest request whose data is shown. */
  let shown = 0;
  return {
    issue: () => ++issued,
    succeeded(request: number): boolean {
      if (request <= shown) {
        return false;
      }
      shown = request;
      return true;
    },
    /** A failure shows no data, so it discards none. */
    failed: (request: number) => request > shown,
    /** Drop every response still to come. */
    forget() {
      shown = issued;
    },
  };
}
