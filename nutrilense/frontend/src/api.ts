import type { Analysis, Manual, ProfileOptions } from "./types";

async function parse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status}).`;
    try {
      const j = await res.json();
      if (j?.detail) detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch { /* keep default */ }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function getProfiles(): Promise<ProfileOptions> {
  return parse(await fetch("/api/profiles"));
}

export async function getHealth(): Promise<{ ocr_engines: string[]; off_index_found: boolean; roi_weights_found: boolean }> {
  return parse(await fetch("/api/health"));
}

export async function analyzeImage(file: File, profiles: string[], flatten: boolean, productName: string, enhance: boolean): Promise<Analysis> {
  const fd = new FormData();
  fd.append("image", file);
  fd.append("profiles", JSON.stringify(profiles));
  fd.append("flatten", String(flatten));
  fd.append("enhance_contrast", String(enhance));
  fd.append("product_name", productName);
  return parse(await fetch("/api/analyze", { method: "POST", body: fd }));
}

export async function analyzeText(body: {
  ingredients_text: string; nutrition_text: string; manual: Manual | null; profiles: string[]; product_name: string;
}): Promise<Analysis> {
  return parse(await fetch("/api/analyze-text", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  }));
}
