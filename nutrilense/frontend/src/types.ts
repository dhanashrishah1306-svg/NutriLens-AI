export type Verdict = "avoid" | "caution" | "no_flags";
export type Light = "green" | "amber" | "red" | null;

export interface ScoreRow { key: string; label: string; value: number | null; unit: string; rda_pct: number | null; light: Light }
export interface Basis {
  rows: ScoreRow[]; hfss: boolean; hfss_reasons: string[]; notes: string[];
  inr: { score: number; raw: number; complete: boolean; components: Record<string, number> };
}
export interface Scoring { primary: Basis | null; primary_basis: "per_serve" | "per_100g" | null; per_serve: Basis | null; per_100g: Basis | null; caveats: string[] }
export interface NutRow { per_100g: number | null; per_serve: number | null; rda_pct: number | null; unit: string; confidence?: string }
export interface Additive { code: string; name: string; class: string; flag: "info" | "caution"; note: string; source: string | null; known: boolean }
export interface ProfileResult { id: string; label: string; verdict: Verdict; reasons: string[] }
export interface AltProduct { name: string; brand: string; code: string; inr: number; basis: string; similarity: number; hfss: boolean; per_100g: Record<string, number> }
export interface Alternatives { category: string | null; static: { name: string; note: string }[]; products: AltProduct[]; source: string; note?: string }

export interface Analysis {
  status: "ok" | "no_label_detected";
  message?: string;
  product_name: string;
    ingredients: {
      raw: string;
      items: { position: number; text: string; simplified_name: string | null; declared_pct: number | null }[];
      additives: Additive[];
    sugars: { hits: { term: string; position: number }[]; distinct_terms: string[]; distinct_count: number; in_first_three: boolean };
    fats: { group: string; label: string; level: "watch" | "info"; hits: { term: string; position: number }[] }[];
    allergens: { contains: Record<string, string[]>; may_contain: Record<string, string[]> };
    veg: { non_veg_terms: string[]; egg_terms: string[]; non_vegan_terms: string[]; uncertain_source_ins: string[] };
    nova: { likely_nova4: boolean; markers: string[]; method: string };
  };
  logo: { detected: "veg" | "non_veg" | null; confidence: number };
  logo_check: { status: string; message: string };
  nutrition: { rows: Record<string, NutRow>; serving_size: { value: number; unit: string } | null; derived: string[]; warnings: string[] } | null;
  scoring: Scoring | null;
  profiles: ProfileResult[];
  alternatives?: Alternatives;
  summary: string[];
  disclaimer: string;
  ocr_text: string;
  meta: Record<string, unknown>;
}

export interface ProfileOptions { conditions: { id: string; label: string }[]; allergies: { id: string; label: string }[] }

export interface Manual { serving_size_g?: number; per_100g: Record<string, number>; per_serve: Record<string, number> }

export type DietaryLifestyle =
  | "vegetarian"
  | "vegan"
  | "jain"
  | "eggetarian"
  | "pescatarian"
  | "non_vegetarian"
  | "flexitarian"
  | "";

export interface UserProfile {
  personalInfo: {
    name: string;
    ageGroup: "child" | "young_adult" | "adult" | "senior" | "";
    activityLevel: "sedentary" | "moderate" | "active" | "";
  };
  dietaryLifestyle: DietaryLifestyle;
  allergies: string[];
  customAllergies: string[];
  foodRestrictions: string[];
  nutritionGoals: string[];
  healthConsiderations: string[];
  analysisPreferences: {
    allergenAlerts: boolean;
    ingredientExplanations: boolean;
    nutritionBreakdown: boolean;
    compatibilityScore: boolean;
    alternatives: boolean;
  };
}

export const DEFAULT_USER_PROFILE: UserProfile = {
  personalInfo: {
    name: "",
    ageGroup: "",
    activityLevel: "",
  },
  dietaryLifestyle: "",
  allergies: [],
  customAllergies: [],
  foodRestrictions: [],
  nutritionGoals: [],
  healthConsiderations: [],
  analysisPreferences: {
    allergenAlerts: true,
    ingredientExplanations: true,
    nutritionBreakdown: true,
    compatibilityScore: true,
    alternatives: true,
  },
};

/**
 * Deeply validates and normalizes any raw or potentially corrupted UserProfile object.
 * Guarantees every array, object, and primitive is initialized without null/undefined crashes.
 */
export function normalizeUserProfile(raw: unknown): UserProfile {
  if (!raw || typeof raw !== "object") return { ...DEFAULT_USER_PROFILE };
  const r = raw as Record<string, unknown>;
  const pi = (r.personalInfo && typeof r.personalInfo === "object" ? r.personalInfo : {}) as Record<string, unknown>;
  const ap = (r.analysisPreferences && typeof r.analysisPreferences === "object" ? r.analysisPreferences : {}) as Record<string, unknown>;

  return {
    personalInfo: {
      name: typeof pi.name === "string" ? pi.name : "",
      ageGroup: (["child", "young_adult", "adult", "senior"].includes(pi.ageGroup as string) ? pi.ageGroup : "") as UserProfile["personalInfo"]["ageGroup"],
      activityLevel: (["sedentary", "moderate", "active"].includes(pi.activityLevel as string) ? pi.activityLevel : "") as UserProfile["personalInfo"]["activityLevel"],
    },
    dietaryLifestyle: (typeof r.dietaryLifestyle === "string" ? r.dietaryLifestyle : "") as DietaryLifestyle,
    allergies: Array.isArray(r.allergies) ? r.allergies.filter((x): x is string => typeof x === "string") : [],
    customAllergies: Array.isArray(r.customAllergies) ? r.customAllergies.filter((x): x is string => typeof x === "string") : [],
    foodRestrictions: Array.isArray(r.foodRestrictions) ? r.foodRestrictions.filter((x): x is string => typeof x === "string") : [],
    nutritionGoals: Array.isArray(r.nutritionGoals) ? r.nutritionGoals.filter((x): x is string => typeof x === "string") : [],
    healthConsiderations: Array.isArray(r.healthConsiderations) ? r.healthConsiderations.filter((x): x is string => typeof x === "string") : [],
    analysisPreferences: {
      allergenAlerts: ap.allergenAlerts !== false,
      ingredientExplanations: ap.ingredientExplanations !== false,
      nutritionBreakdown: ap.nutritionBreakdown !== false,
      compatibilityScore: ap.compatibilityScore !== false,
      alternatives: ap.alternatives !== false,
    },
  };
}
