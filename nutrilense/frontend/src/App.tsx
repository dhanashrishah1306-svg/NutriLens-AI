import { useEffect, useMemo, useState } from "react";
import { analyzeImage, analyzeText, getHealth, getProfiles } from "./api";
import ManualEntry from "./components/ManualEntry";
import ProfileModal from "./components/ProfileModal";
import Results from "./components/Results";
import UploadPanel from "./components/UploadPanel";
import { DEFAULT_USER_PROFILE, normalizeUserProfile, type Analysis, type Manual, type ProfileOptions, type UserProfile } from "./types";

/**
 * Maps the rich UserProfile state into the backend profile identifier strings
 * expected by NutriLens backend (FastAPI /profiles endpoints).
 */
export function deriveBackendProfiles(profile: UserProfile): string[] {
  if (!profile) return [];
  const ids = new Set<string>();

  // 1. Dietary Lifestyle
  if (profile.dietaryLifestyle === "vegetarian" || profile.dietaryLifestyle === "jain") {
    ids.add("vegetarian");
  } else if (profile.dietaryLifestyle === "vegan") {
    ids.add("vegan");
  }

  // 2. Allergies
  for (const a of profile.allergies ?? []) {
    if (a) ids.add(a.startsWith("allergy:") ? a : `allergy:${a}`);
  }

  // 3. Food Restrictions mapped to backend medical profiles
  for (const r of profile.foodRestrictions ?? []) {
    if (r === "lactose_free") ids.add("lactose_intolerance");
    if (r === "gluten_free") ids.add("celiac");
  }

  // 4. Health Considerations
  for (const h of profile.healthConsiderations ?? []) {
    if (h === "type2_diabetes") ids.add("type2_diabetes");
    if (h === "hypertension") ids.add("hypertension");
    if (h === "obesity_pcos") ids.add("obesity_pcos");
  }

  return Array.from(ids);
}

export default function App() {
  const [tab, setTab] = useState<"photo" | "text">("photo");
  const [options, setOptions] = useState<ProfileOptions | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Analysis | null>(null);
  const [engines, setEngines] = useState<string[] | null>(null);

  // Profile modal and user profile state
  const [isProfileModalOpen, setIsProfileModalOpen] = useState(false);
  const [isFirstVisit, setIsFirstVisit] = useState(false);

  // Deeply normalized profile initialization from localStorage
  const [userProfile, setUserProfile] = useState<UserProfile>(() => {
    try {
      const saved = localStorage.getItem("nutrilense_user_profile");
      if (saved) {
        return normalizeUserProfile(JSON.parse(saved));
      }
    } catch {
      // Fallback to default
    }
    return { ...DEFAULT_USER_PROFILE };
  });

  // Calculate backend profile IDs dynamically whenever userProfile changes
  const backendProfileIds = useMemo(() => deriveBackendProfiles(userProfile), [userProfile]);

  useEffect(() => {
    // 1. Fetch available profiles and health status
    getProfiles()
      .then((opts) => {
        setOptions(opts);
        // 2. Check if first-time onboarding is needed
        try {
          const setupDone = localStorage.getItem("nutrilense_profile_setup_done");
          if (!setupDone) {
            setIsFirstVisit(true);
            setIsProfileModalOpen(true);
          }
        } catch {
          // ignore
        }
      })
      .catch(() =>
        setError(
          "Cannot reach the NutriLense backend. Start it with scripts/run_backend (see INSTALL.md)."
        )
      );

    getHealth()
      .then((h) => setEngines(h?.ocr_engines ?? null))
      .catch(() => undefined);
  }, []);

  const handleSaveProfile = (updated: UserProfile) => {
    const normalized = normalizeUserProfile(updated);
    setUserProfile(normalized);
    try {
      localStorage.setItem("nutrilense_user_profile", JSON.stringify(normalized));
      localStorage.setItem("nutrilense_profile_setup_done", "true");
    } catch {
      // ignore
    }
    setIsProfileModalOpen(false);
    setIsFirstVisit(false);
  };

  const handleResetProfile = () => {
    if (window.confirm("Reset all screening preferences to default?")) {
      setUserProfile({ ...DEFAULT_USER_PROFILE });
      try {
        localStorage.removeItem("nutrilense_user_profile");
      } catch {
        // ignore
      }
    }
  };

  const run = async (fn: () => Promise<Analysis>) => {
    setBusy(true);
    setError(null);
    try {
      setResult(await fn());
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  const onPhoto = (file: File, flatten: boolean, name: string, enhance: boolean) =>
    run(() => analyzeImage(file, backendProfileIds, flatten, name, enhance));

  const onText = (ing: string, manual: Manual | null, name: string) =>
    run(() =>
      analyzeText({
        ingredients_text: ing,
        nutrition_text: "",
        manual,
        profiles: backendProfileIds,
        product_name: name,
      })
    );

  // Safe active profile counts
  const totalCustomFilters =
    (userProfile?.dietaryLifestyle ? 1 : 0) +
    (userProfile?.allergies?.length ?? 0) +
    (userProfile?.customAllergies?.length ?? 0) +
    (userProfile?.foodRestrictions?.length ?? 0) +
    (userProfile?.nutritionGoals?.length ?? 0) +
    (userProfile?.healthConsiderations?.length ?? 0);

  return (
    <div className="min-h-screen bg-paper text-ink font-body">
      {/* HEADER */}
      <header className="bg-forest-900 text-white shadow-md">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-5">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-forest-600 text-base font-bold shadow-xs">
                NL
              </span>
              <h1 className="font-display text-3xl font-bold tracking-tight">NutriLense AI</h1>
            </div>
            <p className="mt-1 text-xs text-forest-200">
              AI-Powered Indian Food Label Analysis: Additives, Hidden Sugars, and FSSAI HFSS Compliance.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Quick Profile Launcher in Header */}
            <button
              type="button"
              onClick={() => {
                setIsFirstVisit(false);
                setIsProfileModalOpen(true);
              }}
              className="flex items-center gap-2 rounded-xl bg-forest-800/90 hover:bg-forest-700 border border-forest-600/60 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition-all hover:scale-[1.02]"
            >
              <span>
                {userProfile?.personalInfo?.name
                  ? `👤 ${userProfile.personalInfo.name}'s Profile`
                  : "👤 My Health Profile"}
              </span>
              {totalCustomFilters > 0 ? (
                <span className="rounded-full bg-signal-green px-2 py-0.5 text-[10px] font-extrabold text-white">
                  {totalCustomFilters} Active
                </span>
              ) : (
                <span className="rounded-full bg-forest-600/70 px-2 py-0.5 text-[10px] text-forest-200">
                  Setup
                </span>
              )}
            </button>

            {engines && (
              <span className="rounded-lg bg-forest-800/50 px-2.5 py-1 text-[11px] text-forest-300 border border-forest-800">
                {engines.length ? `Engine: ${engines[0]}` : "Text-only Mode"}
              </span>
            )}
          </div>
        </div>
      </header>

      {/* MAIN TWO-COLUMN WORKSPACE */}
      <main className="mx-auto grid max-w-6xl gap-6 px-4 py-6 lg:grid-cols-[minmax(0,410px)_minmax(0,1fr)]">
        {/* LEFT COLUMN: CONTROLS & ACTIVE PROFILE STATUS */}
        <div className="space-y-5">
          {/* Active Profile Status Card */}
          <div className="rounded-2xl border border-forest-200 bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between mb-2">
              <h3 className="font-display text-sm font-bold text-ink flex items-center gap-1.5">
                <span>🛡️ Personal Screening Profile</span>
              </h3>
              <div className="flex items-center gap-2">
                {totalCustomFilters > 0 && (
                  <button
                    type="button"
                    onClick={handleResetProfile}
                    className="text-[11px] text-forest-500 hover:text-red-700 hover:underline"
                  >
                    Reset
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => {
                    setIsFirstVisit(false);
                    setIsProfileModalOpen(true);
                  }}
                  className="text-xs font-bold text-forest-700 hover:text-forest-900 hover:underline"
                >
                  {totalCustomFilters === 0 ? "+ Set Preferences" : "Edit Profile"}
                </button>
              </div>
            </div>

            {totalCustomFilters === 0 ? (
              <p className="text-xs text-forest-700 leading-normal">
                No personalized dietary preferences set yet. Click{" "}
                <button
                  type="button"
                  onClick={() => setIsProfileModalOpen(true)}
                  className="font-semibold text-forest-800 underline"
                >
                  Set Preferences
                </button>{" "}
                to screen food labels for Diabetes, PCOS, Hypertension, Allergies, and Palm Oil.
              </p>
            ) : (
              <div className="space-y-2.5">
                {/* User Summary Pill */}
                {userProfile?.personalInfo?.name && (
                  <p className="text-xs text-forest-800 font-medium">
                    Screening configured for{" "}
                    <strong className="text-ink">{userProfile.personalInfo.name}</strong>
                    {userProfile.personalInfo.ageGroup && ` (${userProfile.personalInfo.ageGroup})`}
                    {userProfile.personalInfo.activityLevel && ` · ${userProfile.personalInfo.activityLevel} activity`}
                  </p>
                )}

                {/* Dietary Lifestyle Badge */}
                {userProfile?.dietaryLifestyle && (
                  <div className="flex items-center gap-2">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-forest-600">
                      Lifestyle:
                    </span>
                    <span className="rounded-full bg-forest-100 border border-forest-300 px-2.5 py-0.5 text-xs font-bold text-forest-900 capitalize">
                      {userProfile.dietaryLifestyle.replace("_", " ")}
                    </span>
                  </div>
                )}

                {/* Allergies & Restrictions Chips */}
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {/* Allergens */}
                  {(userProfile?.allergies ?? []).map((a) => (
                    <span
                      key={a}
                      className="inline-flex items-center gap-1 rounded-full bg-red-50 border border-red-200 px-2.5 py-0.5 text-[11px] font-medium text-red-900"
                    >
                      🚫 {a.replace("allergy:", "")}
                    </span>
                  ))}

                  {/* Custom Allergies */}
                  {(userProfile?.customAllergies ?? []).map((ca) => (
                    <span
                      key={ca}
                      className="inline-flex items-center gap-1 rounded-full bg-red-50 border border-red-200 px-2.5 py-0.5 text-[11px] font-medium text-red-900"
                    >
                      🚫 {ca}
                    </span>
                  ))}

                  {/* Food Restrictions */}
                  {(userProfile?.foodRestrictions ?? []).map((r) => (
                    <span
                      key={r}
                      className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[11px] font-medium text-amber-900 capitalize"
                    >
                      ⚠️ {r.replace(/_/g, " ")}
                    </span>
                  ))}

                  {/* Nutrition Goals */}
                  {(userProfile?.nutritionGoals ?? []).map((g) => (
                    <span
                      key={g}
                      className="inline-flex items-center gap-1 rounded-full bg-green-50 border border-green-200 px-2.5 py-0.5 text-[11px] font-medium text-green-900 capitalize"
                    >
                      🎯 {g.replace(/_/g, " ")}
                    </span>
                  ))}

                  {/* Health Considerations */}
                  {(userProfile?.healthConsiderations ?? []).map((h) => (
                    <span
                      key={h}
                      className="inline-flex items-center gap-1 rounded-full bg-blue-50 border border-blue-200 px-2.5 py-0.5 text-[11px] font-medium text-blue-900 capitalize"
                    >
                      🩺 {h.replace(/_/g, " ")}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Mode Tabs */}
          <div
            role="tablist"
            aria-label="Input method"
            className="flex rounded-xl border border-forest-200 bg-forest-100/50 p-1 shadow-2xs"
          >
            {(["photo", "text"] as const).map((t) => (
              <button
                key={t}
                role="tab"
                aria-selected={tab === t}
                onClick={() => setTab(t)}
                className={`flex-1 rounded-lg py-2 text-xs font-bold transition-all ${
                  tab === t
                    ? "bg-white text-forest-900 shadow-xs"
                    : "text-forest-700 hover:text-forest-900 hover:bg-forest-50/50"
                }`}
              >
                {t === "photo" ? "📷 Scan Label Photo" : "⌨️ Type Label Values"}
              </button>
            ))}
          </div>

          {/* Input Panel */}
          <div className="rounded-2xl border border-forest-200 bg-white p-4 shadow-xs">
            {tab === "photo" ? (
              <UploadPanel busy={busy} onAnalyze={onPhoto} />
            ) : (
              <ManualEntry busy={busy} onAnalyze={onText} />
            )}
          </div>
        </div>

        {/* RIGHT COLUMN: DETECTION RESULTS IN FIXED SCROLLABLE WINDOW */}
        <div aria-live="polite">
          {error && (
            <div
              role="alert"
              className="mb-4 rounded-xl border border-signal-red bg-red-50 p-4 text-xs font-medium text-red-900 shadow-xs"
            >
              {error}
            </div>
          )}

          {result ? (
            <Results
              a={result}
              userProfile={userProfile}
              onEditProfile={() => setIsProfileModalOpen(true)}
            />
          ) : (
            <div className="flex flex-col h-[750px] max-h-[85vh] rounded-2xl border-2 border-dashed border-forest-200 bg-white p-8 text-center items-center justify-center">
              <div className="h-16 w-16 rounded-2xl bg-forest-50 border border-forest-200 flex items-center justify-center text-3xl shadow-xs mb-4">
                🏷️
              </div>
              <h2 className="font-display text-2xl font-bold text-ink">
                Ready for Food Packaging Scan
              </h2>
              <p className="mt-2 max-w-md text-xs text-forest-700 leading-relaxed">
                Upload or photograph the back of any pre-packaged food packet (showing the Ingredients and Nutritional Information Panel).
              </p>
              <p className="mt-1 max-w-md text-xs text-forest-600">
                NutriLens will transcribe nutrients, identify hidden sugars & additives, verify FSSAI logos, and evaluate personal risks in a dedicated scrollable dashboard.
              </p>

              {totalCustomFilters === 0 && (
                <button
                  type="button"
                  onClick={() => setIsProfileModalOpen(true)}
                  className="mt-5 rounded-xl bg-forest-700 px-4 py-2.5 text-xs font-bold text-white shadow-xs hover:bg-forest-800 transition-all"
                >
                  Set Up Dietary Profile First
                </button>
              )}
            </div>
          )}
        </div>
      </main>

      {/* ONBOARDING & EDIT PROFILE MODAL */}
      <ProfileModal
        isOpen={isProfileModalOpen}
        onClose={() => setIsProfileModalOpen(false)}
        profile={userProfile}
        onSave={handleSaveProfile}
        isFirstVisit={isFirstVisit}
      />
    </div>
  );
}
