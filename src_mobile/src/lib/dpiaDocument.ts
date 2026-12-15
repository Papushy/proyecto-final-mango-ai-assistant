export const DPIA_ASSET_PATH = "/docs/dpia.md";

export async function loadDpiaDocument(): Promise<string> {
  const response = await fetch(DPIA_ASSET_PATH);
  if (!response.ok) {
    throw new Error(`DPIA_UNAVAILABLE:${response.status}`);
  }
  return response.text();
}
