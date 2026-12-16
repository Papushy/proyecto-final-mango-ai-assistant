import { getServerBaseUrl } from "../lib/serverConfig";
import { ApiError } from "./apiError";

const REQUEST_TIMEOUT_MS = 30_000;

async function parseHttpErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data.detail)) {
      return data.detail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            return String((item as { msg: string }).msg);
          }
          return String(item);
        })
        .join("; ");
    }
  } catch {
    // cuerpo vacío o no JSON
  }
  return `El servidor respondió con código ${response.status}.`;
}

export async function apiRequest(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const baseUrl = await getServerBaseUrl();
  const url = `${baseUrl}${path.startsWith("/") ? path : `/${path}`}`;
  const controller = new AbortController();
  const timeout = window.setTimeout(
    () => controller.abort(),
    REQUEST_TIMEOUT_MS,
  );
  try {
    return await fetch(url, {
      ...init,
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        ...init.headers,
      },
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError(
        "El servidor tardó demasiado en responder.",
        "network",
      );
    }
    throw new ApiError(
      "No se pudo conectar con el servidor. Comprueba la URL en «Servidor» y que el backend esté en marcha.",
      "network",
    );
  } finally {
    window.clearTimeout(timeout);
  }
}

export async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const message = await parseHttpErrorMessage(response);
    throw new ApiError(message, "http", response.status);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}