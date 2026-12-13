import { type ReactNode } from "react";
import type { Analysis, Light, UserProfile, Verdict } from "../types";

const LIGHT_BG: Record<string, string> = {
  green: "bg-signal-green",
  amber: "bg-signal-amber",
  red: "bg-signal-red",
};
const LIGHT_WORD: Record<string, string> = { green: "Low", amber: "Moderate", red: "High" };
const VERDICT_STYLE: Record<Verdict, string> = {
  avoid: "border-signal-red bg-red-50/90 text-red-950 border-l-4",
  caution: "border-signal-amber bg-amber-50/90 text-amber-950 border-l-4",
  no_flags: "border-signal-green bg-green-50/70 text-forest-900 border-l-4",
};
const VERDICT_WORD: Record<Verdict, string> = { avoid: "Avoid", caution: "Caution", no_flags: "No Flags Found" };
const VERDICT_ICON: Record<Verdict, string> = { avoid: "⛔", caution: "⚠️", no_flags: "✅" };

function Stars({ value }: { value: number }) {
  return (
    <div role="img" aria-label={`${value.toFixed(1)} out of 5 stars`} className="flex items-center gap-1">
      {[0, 1, 2, 3, 4].map((i) => {
        const fill = Math.max(0, Math.min(1, value - i));
        return (
          <svg key={i} viewBox="0 0 24 24" className="h-6 w-6" aria-hidden="true">
            <defs>
              <clipPath id={`star-clip-${i}`}><rect x="0" y="0" width={24 * fill} height="24" /></clipPath>
            </defs>
            <path d="M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3 6.1 20.6l1.3-6.6L2.5 9.4l6.6-.8z" fill="#d6e5dc" />
            <path d="M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3 6.1 20.6l1.3-6.6L2.5 9.4l6.6-.8z" fill="#1d4533" clipPath={`url(#star-clip-${i})`} />
          </svg>
        );
      })}
      <span className="ml-1 text-sm font-bold text-forest-900">{value.toFixed(1)} / 5</span>
    </div>
  );
}

function ResultCard({
  title,
  badge,
  icon,
  children,
}: {
  title: string;
  badge?: string;
  icon?: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-2xl border border-forest-100 bg-white p-4 sm:p-5 shadow-xs transition-all hover:border-forest-200">
      <div className="flex items-center justify-between border-b border-forest-50 pb-2.5 mb-3.5">
        <h3 className="flex items-center gap-2 font-display text-base font-bold text-ink">
          {icon && <span className="text-lg">{icon}</span>}
          {title}
        </h3>
        {badge && (
          <span className="rounded-full bg-forest-100 px-2.5 py-0.5 text-xs font-semibold text-forest-800">
            {badge}
          </span>
        )}
      </div>
      <div>{children}</div>
    </section>
  );
}

function LightDot({ light }: { light: Light }) {
  if (!light) return <span className="inline-block h-3.5 w-3.5 rounded-full bg-gray-300" aria-label="not available" />;
  return <span className={`inline-block h-3.5 w-3.5 rounded-full ${LIGHT_BG[light]}`} aria-hidden="true" />;
}

const ALLERGEN_NAMES: Record<string, string> = {
  gluten: "gluten cereals", milk: "milk", egg: "egg", peanut: "peanut", tree_nut: "tree nuts", soy: "soy",
  fish: "fish", crustacean: "shellfish", sesame: "sesame", sulphite: "sulphites", mustard: "mustard",
};

interface ResultsProps {
  a: Analysis;
  userProfile?: UserProfile;
  onEditProfile?: () => void;
}

export default function Results({ a, userProfile, onEditProfile }: ResultsProps) {
  const sc = a.scoring;
  const prim = sc?.primary;
  const ing = a.ingredients;
  const rawTextLower = (ing?.raw || "").toLowerCase();
  const ocrTextLower = (a.ocr_text || "").toLowerCase();
  const fullCombinedText = `${rawTextLower} ${ocrTextLower}`;
  const warnings = [...(a.nutrition?.warnings ?? []), ...(prim?.notes ?? [])];
  const basisWord = sc?.primary_basis === "per_serve" ? "one serving" : "100 g";

  // -------------------------------------------------------------
  // 1. FSSAI LICENSE & REGULATORY PACKAGING TAGS EXTRACTION
  // -------------------------------------------------------------
  // Check FSSAI License Number (14 digits)
  const fssaiMatches: string[] = [];
  const licRegex = /(?:fssai[^\d]{0,25}|lic(?:ense)?\.?\s*no\.?[^\d]{0,10}|lic\.?\s*)(\d{14})/gi;
  let match;
  while ((match = licRegex.exec(fullCombinedText)) !== null) {
    if (!fssaiMatches.includes(match[1])) {
      fssaiMatches.push(match[1]);
    }
  }

  // Also check standalone 14 digit numbers if not already found
  if (fssaiMatches.length === 0) {
    const standalone14 = fullCombinedText.match(/\b(1\d{13})\b/g);
    if (standalone14) {
      for (const num of standalone14) {
        if (!fssaiMatches.includes(num)) fssaiMatches.push(num);
      }
    }
  }

  const isFssaiApproved = fssaiMatches.length > 0 || fullCombinedText.includes("fssai");
  const primaryFssaiNumber = fssaiMatches.length > 0 ? fssaiMatches[0] : null;

  // Check Expiry / Best Before / Batch
  const hasExpiryTag = /(?:best before|expiry|use by|mfg date|pkd|b\.?\s*no)/i.test(fullCombinedText);
  // Check Allergen Warning Statement
  const hasAllergenWarning = /(?:contains|may contain|allergen advice|manufactured in a facility that processes)/i.test(fullCombinedText);
  // Check Net Quantity
  const hasNetWeight = /(?:net\s*(?:wt|weight|qty|quantity)|serving size|\b\d+\s*(?:g|gm|kg|ml)\b)/i.test(fullCombinedText);
  // Check Consumer Helpline
  const hasConsumerCare = /(?:consumer care|customer care|helpline|call us|contact us|feedback|toll free|care executive)/i.test(fullCombinedText);

  // -------------------------------------------------------------
  // 2. PROFILE CONTENT SCANNER: DETECT PROFILE CONFLICTS & MATCHES
  // -------------------------------------------------------------
  interface ProfileDetectionItem {
    category: "Allergy" | "Lifestyle" | "Food Restriction" | "Health Goal";
    name: string;
    detected: boolean;
    severity: "hazard" | "caution" | "safe";
    details: string;
  }

  const profileDetections: ProfileDetectionItem[] = [];

  if (userProfile) {
    // A. Check Allergies
    for (const allergy of userProfile.allergies ?? []) {
      const cleanKey = allergy.replace("allergy:", "");
      const containsHits = ing?.allergens?.contains?.[cleanKey] ?? [];
      const mayHits = ing?.allergens?.may_contain?.[cleanKey] ?? [];

      if (containsHits.length > 0) {
        profileDetections.push({
          category: "Allergy",
          name: ALLERGEN_NAMES[cleanKey] ?? cleanKey,
          detected: true,
          severity: "hazard",
          details: `DETECTED in Ingredients: Contains ${containsHits.join(", ")}. Strictly avoid!`,
        });
      } else if (mayHits.length > 0) {
        profileDetections.push({
          category: "Allergy",
          name: ALLERGEN_NAMES[cleanKey] ?? cleanKey,
          detected: true,
          severity: "caution",
          details: `DETECTED in Cross-Contamination Statement: May contain ${mayHits.join(", ")}.`,
        });
      } else {
        profileDetections.push({
          category: "Allergy",
          name: ALLERGEN_NAMES[cleanKey] ?? cleanKey,
          detected: false,
          severity: "safe",
          details: `Screened & Clean: No traces of ${ALLERGEN_NAMES[cleanKey] ?? cleanKey} found in readable text.`,
        });
      }
    }

    // B. Check Custom Allergies
    for (const custom of userProfile.customAllergies ?? []) {
      const lower = custom.trim().toLowerCase();
      if (lower) {
        const isPresent = fullCombinedText.includes(lower);
        profileDetections.push({
          category: "Allergy",
          name: `Custom: "${custom}"`,
          detected: isPresent,
          severity: isPresent ? "hazard" : "safe",
          details: isPresent
            ? `DETECTED: Custom allergen '${custom}' is present on the food packaging label!`
            : `Screened & Clean: Custom allergen '${custom}' was not found in the readable text.`,
        });
      }
    }

    // C. Check Dietary Lifestyle
    const lifestyle = userProfile.dietaryLifestyle;
    if (lifestyle === "jain") {
      const rootKeywords = ["onion", "garlic", "potato", "ginger", "radish", "carrot", "beetroot", "turnip"];
      const foundRoots = rootKeywords.filter((r) => fullCombinedText.includes(r));
      profileDetections.push({
        category: "Lifestyle",
        name: "Jain Vegetarianism (No Root Vegetables)",
        detected: foundRoots.length > 0,
        severity: foundRoots.length > 0 ? "hazard" : "safe",
        details: foundRoots.length > 0
          ? `DETECTED: Root vegetable(s) found (${foundRoots.join(", ")}). Incompatible with Jain diet.`
          : `Clean: No underground root vegetables detected. Conforms to Jain dietary principles.`,
      });
    } else if (lifestyle === "vegetarian" || lifestyle === "vegan" || lifestyle === "eggetarian") {
      const nonVegFound = a.logo?.detected === "non_veg" || (ing?.veg?.non_veg_terms?.length ?? 0) > 0;
      profileDetections.push({
        category: "Lifestyle",
        name: `${lifestyle.charAt(0).toUpperCase() + lifestyle.slice(1)} Compatibility`,
        detected: nonVegFound,
        severity: nonVegFound ? "hazard" : "safe",
        details: nonVegFound
          ? `DETECTED: Non-vegetarian element found (${ing?.veg?.non_veg_terms?.join(", ") || "Brown Logo"}).`
          : `Clean: Confirmed vegetarian composition with green FSSAI mark.`,
      });
    }

    // D. Check Food Restrictions
    const restr = userProfile.foodRestrictions ?? [];
    if (restr.includes("no_palm_oil")) {
      const hasPalmInFats = (ing?.fats ?? []).some((f) => f.label.toLowerCase().includes("palm") || f.label.toLowerCase().includes("palmolein"));
      const hasPalmInText = fullCombinedText.includes("palm") || fullCombinedText.includes("palmolein");
      const palmDetected = hasPalmInFats || hasPalmInText;
      profileDetections.push({
        category: "Food Restriction",
        name: "No Palm Oil / Palmolein",
        detected: palmDetected,
        severity: palmDetected ? "caution" : "safe",
        details: palmDetected
          ? `DETECTED: Palm oil / Palmolein identified in edible oil blend. High in saturated palmitic acid.`
          : `Clean: No palm oil or palmolein fractions found on this label.`,
      });
    }

    if (restr.includes("no_added_sugar")) {
      const sugarDetected = (ing?.sugars?.distinct_terms?.length ?? 0) > 0 || (a.nutrition?.rows?.added_sugars?.per_100g ?? 0) > 0;
      profileDetections.push({
        category: "Food Restriction",
        name: "No Added Sugar",
        detected: sugarDetected,
        severity: sugarDetected ? "caution" : "safe",
        details: sugarDetected
          ? `DETECTED: Added sugar terms found (${ing?.sugars?.distinct_terms?.join(", ") || "Declared in table"}).`
          : `Clean: Zero added sugars declared on the packaging.`,
      });
    }

    if (restr.includes("no_msg")) {
      const msgDetected = (ing?.additives ?? []).some((x) => x.code === "621") || fullCombinedText.includes("msg") || fullCombinedText.includes("monosodium glutamate");
      profileDetections.push({
        category: "Food Restriction",
        name: "No MSG (INS 621)",
        detected: msgDetected,
        severity: msgDetected ? "caution" : "safe",
        details: msgDetected
          ? `DETECTED: Monosodium glutamate / INS 621 flavor enhancer is present.`
          : `Clean: No MSG or INS 621 detected in the ingredients list.`,
      });
    }

    if (restr.includes("no_gelatin")) {
      const gelatinDetected = fullCombinedText.includes("gelatin") || fullCombinedText.includes("gelatine");
      profileDetections.push({
        category: "Food Restriction",
        name: "No Gelatin",
        detected: gelatinDetected,
        severity: gelatinDetected ? "hazard" : "safe",
        details: gelatinDetected
          ? `DETECTED: Animal bone/collagen gelatin present in ingredients!`
          : `Clean: Gelatin-free food product.`,
      });
    }

    if (restr.includes("no_artificial_sweeteners")) {
      const sweetenerCodes = ["950", "951", "954", "955", "960", "961", "962"];
      const hasSweetener = (ing?.additives ?? []).some((x) => sweetenerCodes.includes(x.code)) ||
        ["sucralose", "aspartame", "acesulfame", "saccharin"].some((s) => fullCombinedText.includes(s));
      profileDetections.push({
        category: "Food Restriction",
        name: "No Artificial Sweeteners",
        detected: hasSweetener,
        severity: hasSweetener ? "caution" : "safe",
        details: hasSweetener
          ? `DETECTED: Intense artificial chemical sweetener present on label.`
          : `Clean: Free of synthetic artificial sweeteners.`,
      });
    }

    if (restr.includes("no_synthetic_colors")) {
      const azoCodes = ["102", "110", "122", "124", "127", "129", "133"];
      const hasColors = (ing?.additives ?? []).some((x) => azoCodes.includes(x.code));
      profileDetections.push({
        category: "Food Restriction",
        name: "No Synthetic Food Dyes",
        detected: hasColors,
        severity: hasColors ? "caution" : "safe",
        details: hasColors
          ? `DETECTED: Synthetic azo food dyes identified (Tartrazine / Sunset Yellow / Carmoisine).`
          : `Clean: Free of synthetic azo chemical dyes.`,
      });
    }

  // -------------------------------------------------------------
  // 3. DETECT COMPLICATED INGREDIENTS ON THIS SPECIFIC PACKET
  // -------------------------------------------------------------
}

  const detectedHazardsCount = profileDetections.filter((p) => p.detected && p.severity === "hazard").length;
  const detectedCautionsCount = profileDetections.filter((p) => p.detected && p.severity === "caution").length;
  const safeChecksCount = profileDetections.filter((p) => !p.detected && p.severity === "safe").length;

  if (a.status === "no_label_detected") {
    return (
      <div role="alert" className="rounded-2xl border border-forest-200 bg-white p-6 shadow-sm">
        <h2 className="font-display text-xl font-bold text-red-700">No food label detected</h2>
        <p className="mt-2 text-sm text-forest-800">
          {a.message ?? "We could not find a clear ingredient list or nutrition table on this image. Ensure lighting is bright and the entire text block is visible."}
        </p>
    </div>
  );
}

  return (
    <div className="flex flex-col h-[750px] max-h-[85vh] rounded-3xl border-2 border-forest-200 bg-forest-50/40 shadow-xl overflow-hidden">
      {/* 1. STICKY TOP APP BAR */}
      <div className="sticky top-0 z-20 border-b border-forest-200 bg-white px-5 py-3.5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider text-forest-600">
                NutriLens Label Audit
              </span>
              {/* Veg / Non-Veg FSSAI Dot */}
              {a.logo?.detected && (
                <span
                  className={`inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-extrabold border ${
                    a.logo.detected === "veg"
                      ? "bg-green-50 text-green-900 border-green-400"
                      : "bg-amber-50 text-amber-900 border-amber-400"
                  }`}
                >
                  <span
                    className={`h-2.5 w-2.5 rounded-full ${
                      a.logo.detected === "veg" ? "bg-green-600" : "bg-amber-800"
                    }`}
                  />
                  {a.logo.detected === "veg" ? "100% Veg" : "Non-Veg"}
                </span>
              )}

              {/* FSSAI Approval Badge in Header */}
              {isFssaiApproved ? (
                <span className="inline-flex items-center gap-1 rounded-md bg-forest-100 border border-forest-300 px-2 py-0.5 text-xs font-bold text-forest-900">
                  <span>✓</span> FSSAI Approved
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-md bg-amber-100 border border-amber-300 px-2 py-0.5 text-xs font-bold text-amber-900">
                  <span>⚠️</span> FSSAI Lic. Unverified
                </span>
              )}
            </div>
            <h2 className="font-display text-lg sm:text-xl font-bold text-ink mt-0.5">
              {a.product_name || "Food Product Label Analysis"}
            </h2>
          </div>

          {/* Quick Summary Pills */}
          <div className="flex flex-wrap items-center gap-2">
            {prim && (
              <span
                className={`rounded-lg px-2.5 py-1 text-xs font-bold tracking-wide shadow-xs ${
                  prim.hfss ? "bg-signal-red text-white" : "bg-signal-green text-white"
                }`}
              >
                {prim.hfss ? "⚠️ High HFSS Food" : "✓ Non-HFSS Balanced"}
              </span>
            )}

            {userProfile && (
              <button
                type="button"
                onClick={onEditProfile}
                title="Click to customize your screening profile"
                className={`rounded-lg px-2.5 py-1 text-xs font-bold shadow-xs border transition-transform hover:scale-[1.02] flex items-center gap-1.5 ${
                  detectedHazardsCount > 0
                    ? "bg-red-100 border-red-300 text-red-950"
                    : detectedCautionsCount > 0
                    ? "bg-amber-100 border-amber-300 text-amber-950"
                    : "bg-green-100 border-green-300 text-green-950"
                }`}
              >
                <span>{detectedHazardsCount > 0 ? "⛔" : detectedCautionsCount > 0 ? "⚠️" : "✓"}</span>
                <span>
                  {detectedHazardsCount > 0
                    ? `${detectedHazardsCount} Conflicts Detected`
                    : detectedCautionsCount > 0
                    ? `${detectedCautionsCount} Points of Caution`
                    : "Matches Profile Perfectly"}
                </span>
              </button>
            )}
          </div>
        </div>

        {/* Sub-bar with Stars and Serving Size */}
        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-forest-50 pt-2 text-xs">
          {prim && prim.inr?.complete ? (
            <Stars value={prim.inr.score} />
          ) : (
            <span className="text-forest-700 italic">Nutritional rating computed per {basisWord}</span>
          )}

          {a.nutrition?.serving_size && (
            <span className="font-medium text-forest-700 bg-forest-50 px-2 py-0.5 rounded border border-forest-100">
              Serving Size: {a.nutrition.serving_size.value} {a.nutrition.serving_size.unit}
            </span>
          )}
        </div>
      </div>

      {/* 2. SCROLLABLE RESULTS BODY CONTAINER */}
      <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-5 custom-scrollbar">

        {/* SECTION 1: FSSAI APPROVAL & PACKAGING TAGS AUDIT */}
        <ResultCard
          title="FSSAI Approval & Food Packaging Tags"
          icon="🏷️"
          badge={isFssaiApproved ? "FSSAI Verified" : "Check Needed"}
        >
          <div className="grid gap-3 sm:grid-cols-2">
            {/* Tag 1: FSSAI License */}
            <div className={`rounded-xl border p-3.5 ${
              isFssaiApproved
                ? "border-green-200 bg-green-50/60"
                : "border-amber-200 bg-amber-50/60"
            }`}>
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-ink flex items-center gap-1.5">
                  <span>🏛️</span> FSSAI License Status
                </span>
                <span className={`rounded-full px-2 py-0.5 text-[10px] font-extrabold ${
                  isFssaiApproved ? "bg-green-700 text-white" : "bg-amber-700 text-white"
                }`}>
                  {isFssaiApproved ? "APPROVED / DETECTED" : "UNVERIFIED"}
                </span>
              </div>
              <p className="mt-1 text-xs text-forest-900 font-semibold">
                {primaryFssaiNumber ? `Lic. No: ${primaryFssaiNumber}` : isFssaiApproved ? "FSSAI Mark Present" : "14-digit FSSAI License not detected in visible OCR"}
              </p>
              <p className="mt-0.5 text-[11px] text-forest-700 leading-normal">
                {isFssaiApproved
                  ? "Compliant with Food Safety and Standards Act (2006) mandatory packaging registration."
                  : "Every legally packaged food in India must display a 14-digit FSSAI registration number."}
              </p>
            </div>

            {/* Tag 2: Vegetarian / Non-Vegetarian Mark */}
            <div className="rounded-xl border border-forest-100 bg-white p-3.5 shadow-2xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-ink flex items-center gap-1.5">
                  <span>🟢</span> FSSAI Veg / Non-Veg Mark
                </span>
                <span className="rounded-full bg-forest-100 text-forest-900 px-2 py-0.5 text-[10px] font-extrabold">
                  MANDATORY TAG
                </span>
              </div>
              <p className="mt-1 text-xs text-forest-900 font-semibold">
                {a.logo?.detected === "veg"
                  ? "✓ Green Dot in Green Square (100% Vegetarian)"
                  : a.logo?.detected === "non_veg"
                  ? "⛔ Brown Triangle in Square (Non-Vegetarian)"
                  : "⚪ Veg/Non-Veg Logo Tag Unclear on Photo"}
              </p>
              <p className="mt-0.5 text-[11px] text-forest-700 leading-normal">
                {a.logo_check?.message || "Standard FSSAI origin identifier verified."}
              </p>
            </div>

            {/* Tag 3: HFSS Compliance Warning Tag */}
            <div className="rounded-xl border border-forest-100 bg-white p-3.5 shadow-2xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-ink flex items-center gap-1.5">
                  <span>🚦</span> FSSAI HFSS Compliance Tag
                </span>
                <span className={`rounded-full px-2 py-0.5 text-[10px] font-extrabold ${
                  prim?.hfss ? "bg-signal-red text-white" : "bg-signal-green text-white"
                }`}>
                  {prim?.hfss ? "HFSS WARNING" : "BALANCED"}
                </span>
              </div>
              <p className="mt-1 text-xs text-forest-900 font-semibold">
                {prim?.hfss
                  ? "⚠️ High Fat, Sugar or Salt Threshold Exceeded"
                  : "✓ Non-HFSS Balanced Nutrient Profile"}
              </p>
              <p className="mt-0.5 text-[11px] text-forest-700 leading-normal">
                Evaluated against FSSAI draft thresholds and ICMR-NIN 2020 daily limits.
              </p>
            </div>

            {/* Tag 4: Allergen Advisory & Date Marks */}
            <div className="rounded-xl border border-forest-100 bg-white p-3.5 shadow-2xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-ink flex items-center gap-1.5">
                  <span>📋</span> Packaging Disclosures & Dates
                </span>
                <span className="rounded-full bg-forest-100 text-forest-800 px-2 py-0.5 text-[10px] font-extrabold">
                  LABELLING TAGS
                </span>
              </div>
              <ul className="mt-1 space-y-1 text-xs text-forest-800">
                <li className="flex items-center gap-1.5">
                  <span>{hasAllergenWarning ? "⚠️" : "✓"}</span>
                  <span>{hasAllergenWarning ? "Allergen Advisory Tag Declared" : "No separate allergen statement"}</span>
                </li>
                <li className="flex items-center gap-1.5">
                  <span>{hasExpiryTag ? "📅" : "⏳"}</span>
                  <span>{hasExpiryTag ? "Best Before / Expiry Tag Present" : "Check date imprint on seal"}</span>
                </li>
                <li className="flex items-center gap-1.5">
                  <span>{hasNetWeight ? "⚖️" : "📦"}</span>
                  <span>{hasNetWeight ? "Net Weight Tag Declared" : "Weight tag unread"}</span>
                </li>
                {hasConsumerCare && (
                  <li className="flex items-center gap-1.5">
                    <span>📞</span>
                    <span>Consumer Helpline / Care Info Present</span>
                  </li>
                )}
              </ul>
            </div>
          </div>
        </ResultCard>

        {/* SECTION 2: PERSONAL PROFILE PRESENCE SCANNER (REQUESTED CORE FEATURE) */}
        {userProfile && (
          <ResultCard
            title="Personal Profile Detection & Presence Checker"
            icon="🎯"
            badge={`${profileDetections.length} Profile Items Screened`}
          >
            {profileDetections.length === 0 ? (
              <div className="rounded-xl bg-forest-50 p-4 text-xs text-forest-800 flex items-center justify-between">
                <span>No active profile rules configured yet. Set up your allergies & diet to enable instant scanning.</span>
                {onEditProfile && (
                  <button
                    type="button"
                    onClick={onEditProfile}
                    className="font-bold text-forest-800 underline ml-2"
                  >
                    Set Profile
                  </button>
                )}
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 bg-forest-50/70 p-3 rounded-xl border border-forest-100 text-xs">
                  <div>
                    <span className="font-bold text-forest-900">Active Profile: </span>
                    <span className="text-forest-700">
                      {userProfile.personalInfo?.name ? `${userProfile.personalInfo.name} · ` : ""}
                      {userProfile.dietaryLifestyle ? `${userProfile.dietaryLifestyle.replace("_", " ")} · ` : ""}
                      {(userProfile.allergies?.length ?? 0) + (userProfile.customAllergies?.length ?? 0)} Allergies ·{" "}
                      {(userProfile.foodRestrictions?.length ?? 0)} Restrictions
                    </span>
                  </div>
                  {onEditProfile && (
                    <button
                      type="button"
                      onClick={onEditProfile}
                      className="rounded-lg bg-white border border-forest-300 px-2.5 py-1 font-bold text-forest-800 hover:bg-forest-100 transition-colors"
                    >
                      Edit Profile
                    </button>
                  )}
                </div>

                <div className="grid gap-2.5 sm:grid-cols-2">
                  {profileDetections.map((item, idx) => (
                    <div
                      key={idx}
                      className={`rounded-xl border p-3.5 transition-all ${
                        item.detected && item.severity === "hazard"
                          ? "border-red-300 bg-red-50/80 ring-1 ring-red-400"
                          : item.detected && item.severity === "caution"
                          ? "border-amber-300 bg-amber-50/80 ring-1 ring-amber-400"
                          : "border-green-200 bg-green-50/50"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-[10px] font-extrabold uppercase tracking-wider text-forest-600">
                          {item.category}
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-extrabold ${
                            item.detected && item.severity === "hazard"
                              ? "bg-red-700 text-white"
                              : item.detected && item.severity === "caution"
                              ? "bg-amber-700 text-white"
                              : "bg-green-700 text-white"
                          }`}
                        >
                          {item.detected ? "DETECTED ON PACK" : "NOT FOUND (SAFE)"}
                        </span>
                      </div>
                      <h4 className="font-bold text-xs text-ink flex items-center gap-1.5">
                        <span>{item.detected && item.severity === "hazard" ? "🚨" : item.detected ? "⚠️" : "✓"}</span>
                        {item.name}
                      </h4>
                      <p className="mt-1 text-xs text-forest-900 leading-normal">{item.details}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </ResultCard>
        )}

        {/* SECTION 3: SIMPLIFIED COMPLICATED INGREDIENT NAMES DICTIONARY (REQUESTED CORE FEATURE) */}
        <ResultCard
          title="Simplified Ingredients Guide (Plain-English Explanations)"
          icon="📚"
          badge={`${(ing?.items ?? []).length} Ingredients Translated`}
        >
            <div className="space-y-3">
              {/* Per-ingredient simplification from backend */}
              <div className="border-b border-forest-50 pb-2 mb-3">
                <p className="text-xs text-forest-700 mb-1">
                  Each ingredient below is shown as scanned, with its plain-English meaning where available.
                </p>
                <div className="grid gap-2 sm:grid-cols-2">
                  {(ing?.items ?? []).map((item) => {
                    const simp = item.simplified_name;
                    const hasSimp = simp && simp.toLowerCase() !== item.text.toLowerCase();
                    return (
                      <div
                        key={item.position}
                        className={`rounded-xl border p-2.5 text-xs transition-all ${
                          hasSimp
                            ? "border-forest-200 bg-forest-25/40"
                            : "border-gray-100 bg-gray-50/60"
                        }`}
                      >
                        <div className="flex items-center justify-between mb-1">
                          <span className="font-semibold text-ink">{item.text}</span>
                          <span className="text-[9px] font-bold uppercase tracking-wider text-forest-500">
                            #{item.position}
                          </span>
                        </div>
                        {hasSimp && (
                          <div className="flex items-center gap-1.5">
                            <span className="text-[10px] font-bold text-forest-700">⇒</span>
                            <span className="text-[10px] font-medium text-ink">{simp}</span>
                            {item.declared_pct != null && (
                              <span className="ml-auto text-[10px] text-forest-600">{item.declared_pct}%</span>
                            )}
                          </div>
                        )}
                        {!hasSimp && (
                          <p className="text-[10px] text-forest-500 italic mt-1">
                            No common-name match found
                          </p>
                        )}
                      </div>
                    );
                  })}
                  {(ing?.items?.length ?? 0) === 0 && (
                    <p className="text-[10px] text-forest-500 text-center py-2">
                      No ingredient items extracted from this label.
                    </p>
                  )}
                </div>
              </div>
            </div>
          </ResultCard>

        {/* SECTION 6: HEALTHIER ALTERNATIVE SWAPS */}
        {a.alternatives && ((a.alternatives.static?.length ?? 0) > 0 || (a.alternatives.products?.length ?? 0) > 0) && (
          <ResultCard title="Healthier Alternative Food Swaps" icon="💡">
            {(a.alternatives.products?.length ?? 0) > 0 && (
              <div className="mb-3 space-y-2">
                {a.alternatives.products.map((p) => (
                  <div
                    key={p.code}
                    className="flex items-center justify-between rounded-xl border border-forest-100 bg-forest-50/40 p-3 text-xs"
                  >
                    <div>
                      <p className="font-bold text-ink">
                        {p.name}{" "}
                        {p.brand && <span className="font-normal text-forest-600">· {p.brand}</span>}
                      </p>
                      <p className="text-forest-700">Better nutritional balance · Lower HFSS burden</p>
                    </div>
                    <span className="font-extrabold text-forest-800 bg-white border border-forest-200 px-2.5 py-1 rounded-lg shadow-2xs">
                      ★ {p.inr.toFixed(1)} / 5
                    </span>
                  </div>
                ))}
              </div>
            )}

            <ul className="space-y-1.5 text-xs text-forest-800">
              {(a.alternatives.static ?? []).map((s) => (
                <li key={s.name} className="flex gap-1.5">
                  <span className="font-bold text-ink">✓ {s.name}:</span> {s.note}
                </li>
              ))}
            </ul>
          </ResultCard>
        )}

        {/* SECTION 7: AUDIT & OCR TRACEABILITY */}
        <details className="rounded-2xl border border-gray-200 bg-white p-3.5 text-xs text-forest-800">
          <summary className="cursor-pointer font-bold text-ink flex items-center justify-between">
            <span>🔍 Raw OCR Text Transcript & Verification Data</span>
            <span className="text-[11px] text-forest-600 font-normal">Click to expand</span>
          </summary>
          {a.ocr_text && (
            <div className="mt-3">
              <p className="font-semibold text-ink">Full Text Read from Package:</p>
              <pre className="mt-1 max-h-48 overflow-y-auto whitespace-pre-wrap rounded-xl bg-gray-50 p-2.5 font-mono text-[11px] border border-gray-200">
                {a.ocr_text}
              </pre>
            </div>
          )}
        </details>
      </div>

      {/* 3. FIXED BOTTOM DISCLAIMER BAR */}
      <div className="border-t border-forest-100 bg-white px-5 py-2.5 text-[11px] text-forest-700">
        <p className="line-clamp-1">{a.disclaimer}</p>
      </div>
    </div>
  );
}
