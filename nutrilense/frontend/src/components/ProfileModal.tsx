import { useState, useEffect, useMemo } from "react";
import { DEFAULT_USER_PROFILE, normalizeUserProfile, type UserProfile, type DietaryLifestyle } from "../types";

export { DEFAULT_USER_PROFILE, normalizeUserProfile };

interface Props {
  isOpen: boolean;
  onClose: () => void;
  profile: UserProfile;
  onSave: (updatedProfile: UserProfile) => void;
  isFirstVisit?: boolean;
}

export default function ProfileModal({
  isOpen,
  onClose,
  profile,
  onSave,
  isFirstVisit = false,
}: Props) {
  const [draft, setDraft] = useState<UserProfile>(() => normalizeUserProfile(profile));
  const [activeTab, setActiveTab] = useState<"personal" | "diet" | "allergies" | "restrictions" | "goals" | "health" | "preferences">("personal");
  const [customInput, setCustomInput] = useState("");

  useEffect(() => {
    if (isOpen) {
      setDraft(normalizeUserProfile(profile));
    }
  }, [profile, isOpen]);

  // Safe Completion calculation with null checks
  const completionPercentage = useMemo(() => {
    let score = 0;
    const pi = draft.personalInfo ?? {};
    if (pi.name?.trim()) score += 10;
    if (pi.ageGroup) score += 5;
    if (pi.activityLevel) score += 5;

    // Lifestyle (20%)
    if (draft.dietaryLifestyle) score += 20;

    // Allergies / Restrictions (20%)
    const allCount = (draft.allergies?.length ?? 0) + (draft.customAllergies?.length ?? 0) + (draft.foodRestrictions?.length ?? 0);
    if (allCount > 0) score += 20;

    // Nutrition Goals (20%)
    if ((draft.nutritionGoals?.length ?? 0) > 0) score += 20;

    // Health Considerations or Preferences (20%)
    if ((draft.healthConsiderations?.length ?? 0) > 0) {
      score += 20;
    } else {
      score += 10;
    }

    return Math.min(100, score);
  }, [draft]);

  if (!isOpen) return null;

  const toggleAllergy = (key: string) => {
    setDraft((prev) => {
      const arr = prev.allergies ?? [];
      return {
        ...prev,
        allergies: arr.includes(key) ? arr.filter((k) => k !== key) : [...arr, key],
      };
    });
  };

  const addCustomAllergy = () => {
    const trimmed = customInput.trim();
    if (!trimmed) return;
    setDraft((prev) => {
      const arr = prev.customAllergies ?? [];
      if (!arr.some((a) => a.toLowerCase() === trimmed.toLowerCase())) {
        return { ...prev, customAllergies: [...arr, trimmed] };
      }
      return prev;
    });
    setCustomInput("");
  };

  const removeCustomAllergy = (name: string) => {
    setDraft((prev) => ({
      ...prev,
      customAllergies: (prev.customAllergies ?? []).filter((a) => a !== name),
    }));
  };

  const toggleRestriction = (key: string) => {
    setDraft((prev) => {
      const arr = prev.foodRestrictions ?? [];
      return {
        ...prev,
        foodRestrictions: arr.includes(key) ? arr.filter((k) => k !== key) : [...arr, key],
      };
    });
  };

  const toggleNutritionGoal = (key: string) => {
    setDraft((prev) => {
      const arr = prev.nutritionGoals ?? [];
      return {
        ...prev,
        nutritionGoals: arr.includes(key) ? arr.filter((k) => k !== key) : [...arr, key],
      };
    });
  };

  const toggleHealth = (key: string) => {
    setDraft((prev) => {
      const arr = prev.healthConsiderations ?? [];
      return {
        ...prev,
        healthConsiderations: arr.includes(key) ? arr.filter((k) => k !== key) : [...arr, key],
      };
    });
  };

  const togglePreference = (key: keyof UserProfile["analysisPreferences"]) => {
    setDraft((prev) => ({
      ...prev,
      analysisPreferences: {
        ...prev.analysisPreferences,
        [key]: !prev.analysisPreferences?.[key],
      },
    }));
  };

  const handleSave = () => {
    onSave(normalizeUserProfile(draft));
    onClose();
  };

  const handleReset = () => {
    if (window.confirm("Reset all profile preferences to default?")) {
      setDraft({ ...DEFAULT_USER_PROFILE });
    }
  };

  // Lifestyle definitions
  const lifestyles: { id: DietaryLifestyle; label: string; icon: string; desc: string }[] = [
    { id: "vegetarian", label: "Vegetarian", icon: "🟢", desc: "No meat, poultry, fish, or gelatin. Dairy & plant foods allowed." },
    { id: "vegan", label: "Vegan", icon: "🌱", desc: "100% plant-based. No dairy, eggs, honey, or animal derivatives." },
    { id: "jain", label: "Jain Vegetarian", icon: "☸️", desc: "Strict vegetarian. Excludes all root vegetables (onion, garlic, potato)." },
    { id: "eggetarian", label: "Eggetarian", icon: "🥚", desc: "Vegetarian diet with inclusion of whole eggs and egg derivatives." },
    { id: "pescatarian", label: "Pescatarian", icon: "🐟", desc: "Plant-based diet with fish and seafood. No red meat or poultry." },
    { id: "non_vegetarian", label: "Non-Vegetarian", icon: "🍗", desc: "Omnivorous diet. All foods, meats, and seafood permitted." },
    { id: "flexitarian", label: "Flexitarian", icon: "🥗", desc: "Primarily plant-forward diet with occasional meat or poultry intake." },
  ];

  // Allergy definitions
  const allergenOptions = [
    { id: "peanut", label: "Peanuts", icon: "🥜", desc: "Peanut butter, groundnut oil, peanut meal" },
    { id: "tree_nut", label: "Tree Nuts", icon: "🌰", desc: "Almonds, cashews, walnuts, pistachios, hazelnuts" },
    { id: "milk", label: "Milk & Dairy", icon: "🥛", desc: "Milk solids, whey, casein, butter, cheese" },
    { id: "soy", label: "Soy & Lecithin", icon: "🌱", desc: "Soy flour, soybean oil, hydrolysed soy, INS 322" },
    { id: "gluten", label: "Gluten & Wheat", icon: "🌾", desc: "Wheat, maida, suji, barley, rye, malt" },
    { id: "egg", label: "Eggs", icon: "🍳", desc: "Egg powder, albumin, globulin, ovalbumin" },
    { id: "fish", label: "Fish", icon: "🐟", desc: "Fish gelatin, isinglass, seafood broths" },
    { id: "crustacean", label: "Shellfish", icon: "🦐", desc: "Prawns, shrimp, crab, lobster extracts" },
    { id: "sesame", label: "Sesame (Til)", icon: "🥯", desc: "Sesame seeds, sesame oil, tahini paste" },
    { id: "mustard", label: "Mustard (Rai)", icon: "🌭", desc: "Mustard seeds, sarson oil, mustard flour" },
  ];

  // Food restrictions
  const restrictions = [
    { id: "no_palm_oil", label: "No Palm Oil / Palmolein", icon: "🌴", desc: "Avoids cheap refined palm fractions high in saturated palmitic acid" },
    { id: "no_added_sugar", label: "No Added Sugar", icon: "🍬", desc: "Zero added sucrose, dextrose, invert syrup, or maltodextrin" },
    { id: "lactose_free", label: "Lactose-Free", icon: "🧀", desc: "Eliminates lactose-containing milk and whey derivatives" },
    { id: "gluten_free", label: "Gluten-Free", icon: "🌾", desc: "Strict avoidance of all wheat and gluten cross-contaminants" },
    { id: "no_gelatin", label: "No Gelatin", icon: "🍮", desc: "Avoids animal bone and connective tissue gelling agents" },
    { id: "no_msg", label: "No MSG (INS 621)", icon: "🧂", desc: "Flags Monosodium Glutamate and artificial flavor enhancers" },
    { id: "no_artificial_sweeteners", label: "No Artificial Sweeteners", icon: "🧪", desc: "Flags sucralose, aspartame, acesulfame-K, and saccharin" },
    { id: "no_synthetic_colors", label: "No Synthetic Food Colors", icon: "🎨", desc: "Flags azo dyes: Tartrazine (102), Sunset Yellow (110), Carmoisine" },
    { id: "no_preservatives", label: "No Chemical Preservatives", icon: "⏳", desc: "Flags synthetic benzoates (211), sulphites (223), and nitrites" },
  ];

  // Nutrition goals
  const goals = [
    { id: "low_sugar", label: "Low Sugar Intake", icon: "📉", desc: "Target < 5% daily limit of free sugars per serving" },
    { id: "low_sodium", label: "Low Sodium / Salt", icon: "🧂", desc: "Target < 120 mg sodium per 100g to maintain blood pressure" },
    { id: "high_protein", label: "High Protein", icon: "💪", desc: "Prioritizes products with >= 10g protein per 100g" },
    { id: "high_fibre", label: "High Dietary Fibre", icon: "🌾", desc: "Promotes digestive wellness: >= 5g fiber per 100g" },
    { id: "low_sat_fat", label: "Low Saturated Fat", icon: "🫀", desc: "Target < 1.5g saturated fat per 100g for cardiovascular health" },
    { id: "balanced_nutrition", label: "Balanced / Calorie Control", icon: "⚖️", desc: "Moderate caloric density and balanced macronutrient distribution" },
  ];

  // Health considerations
  const healthItems = [
    { id: "type2_diabetes", label: "Type 2 Diabetes / Pre-diabetes", icon: "🩸", desc: "Monitors glycemic spikes, added sugars, and refined wheat flour (maida)" },
    { id: "hypertension", label: "Hypertension (High BP)", icon: "❤️", desc: "Strictly monitors sodium density (> 400 mg/serve) and hidden sodium salts" },
    { id: "obesity_pcos", label: "PCOS / PCOD", icon: "🌸", desc: "Flags insulin spikes, high-glycemic carbohydrates (puffed rice), and inflammatory palm oil" },
    { id: "high_cholesterol", label: "High Cholesterol / Heart Health", icon: "🫀", desc: "Flags saturated fatty acids (> 10% limit) and trans fat traces" },
    { id: "fatty_liver", label: "Fatty Liver (NAFLD) / Gut Health", icon: "🩺", desc: "Flags high-fructose corn syrups, ultra-processed markers (NOVA 4), and artificial additives" },
    { id: "kidney_health", label: "Kidney Wellness", icon: "💧", desc: "Monitors heavy sodium loads and artificial phosphate additives" },
  ];

  const allergiesCount = (draft.allergies?.length ?? 0) + (draft.customAllergies?.length ?? 0);
  const restrCount = draft.foodRestrictions?.length ?? 0;
  const goalsCount = draft.nutritionGoals?.length ?? 0;
  const healthCount = draft.healthConsiderations?.length ?? 0;

  return (
    <div
      role="dialog"
      aria-modal="true"
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/60 p-3 sm:p-4 backdrop-blur-sm animate-in fade-in duration-200"
    >
      <div className="relative w-full max-w-4xl rounded-3xl border border-forest-200 bg-[#fbfcf9] shadow-2xl transition-all overflow-hidden flex flex-col max-h-[92vh]">
        {/* HEADER: Forest Green & Cream Theme */}
        <div className="border-b border-forest-100 bg-forest-900 px-6 py-5 text-white">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-forest-700 text-sm font-bold text-forest-100 shadow-xs">
                  👤
                </span>
                <span className="text-xs font-bold uppercase tracking-wider text-forest-200">
                  {isFirstVisit ? "First-Time Setup" : "User Profile Configuration"}
                </span>
              </div>
              <h2 className="mt-1 font-display text-2xl font-bold tracking-tight text-white sm:text-3xl">
                Personalized Dietary & Health Profile
              </h2>
              <p className="mt-1 text-xs text-forest-200 max-w-2xl leading-relaxed">
                Customize how NutriLens analyzes food packaging. Your selected allergies, restrictions, and health conditions will automatically flag risks on every scanned label.
              </p>
            </div>

            <button
              type="button"
              onClick={onClose}
              className="rounded-full bg-forest-800 p-2 text-forest-200 hover:bg-forest-700 hover:text-white transition-colors"
              aria-label="Close modal"
            >
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          {/* Profile Completion Indicator */}
          <div className="mt-5 rounded-2xl bg-forest-800/80 p-3.5 border border-forest-700/60 shadow-xs">
            <div className="flex items-center justify-between text-xs font-semibold mb-1.5">
              <span className="flex items-center gap-1.5 text-forest-100">
                <span>🎯</span> Profile Optimization Status
              </span>
              <span className="text-forest-200 font-bold">{completionPercentage}% Completed</span>
            </div>
            <div className="h-2 w-full rounded-full bg-forest-950/60 overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-forest-400 via-forest-300 to-signal-green transition-all duration-500"
                style={{ width: `${completionPercentage}%` }}
              />
            </div>
            <p className="mt-1.5 text-[11px] text-forest-300">
              {completionPercentage < 60
                ? "💡 Select your lifestyle, allergies, and nutrition goals for accurate health screening."
                : "✓ Excellent! NutriLens has high personalization fidelity for food label audits."}
            </p>
          </div>

          {/* Navigation Pill Tabs */}
          <div className="mt-4 flex flex-wrap gap-1.5 border-t border-forest-800/80 pt-3 text-xs">
            {[
              { id: "personal", label: "Personal Info", icon: "👤" },
              { id: "diet", label: "Dietary Lifestyle", icon: "🥗" },
              { id: "allergies", label: `Allergies (${allergiesCount})`, icon: "⚠️" },
              { id: "restrictions", label: `Restrictions (${restrCount})`, icon: "🚫" },
              { id: "goals", label: `Goals (${goalsCount})`, icon: "🎯" },
              { id: "health", label: `Health (${healthCount})`, icon: "🩺" },
              { id: "preferences", label: "Scan Preferences", icon: "⚙️" },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id as typeof activeTab)}
                className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 font-semibold transition-all ${
                  activeTab === tab.id
                    ? "bg-white text-forest-900 shadow-sm"
                    : "text-forest-200 hover:bg-forest-800 hover:text-white"
                }`}
              >
                <span>{tab.icon}</span>
                <span>{tab.label}</span>
              </button>
            ))}
          </div>
        </div>

        {/* SCROLLABLE BODY (Cream Background, White Cards) */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6 custom-scrollbar bg-[#fbfcf9]">
          {/* TAB 1: PERSONAL INFORMATION */}
          {activeTab === "personal" && (
            <div className="space-y-4 animate-in fade-in duration-150">
              <div className="rounded-2xl border border-forest-100 bg-white p-5 shadow-sm">
                <h3 className="font-display text-lg font-bold text-ink flex items-center gap-2 mb-1">
                  <span>👤</span> Personal Information
                </h3>
                <p className="text-xs text-forest-700 mb-4">
                  Basic details help tailor daily reference values (RDA) and serving size guidance.
                </p>

                <div className="space-y-4">
                  <div>
                    <label className="block text-xs font-bold text-forest-800 mb-1">
                      Your Name or Profile Nickname (Optional)
                    </label>
                    <input
                      type="text"
                      value={draft.personalInfo?.name ?? ""}
                      onChange={(e) =>
                        setDraft((prev) => ({
                          ...prev,
                          personalInfo: { ...(prev.personalInfo ?? {}), name: e.target.value, ageGroup: prev.personalInfo?.ageGroup ?? "", activityLevel: prev.personalInfo?.activityLevel ?? "" },
                        }))
                      }
                      placeholder="e.g. Aditi Sharma"
                      className="w-full rounded-xl border border-forest-200 bg-white px-3.5 py-2.5 text-xs text-ink focus:border-forest-600 focus:outline-hidden focus:ring-1 focus:ring-forest-600"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-forest-800 mb-1.5">
                      Age Bracket
                    </label>
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                      {[
                        { id: "child", label: "Child (< 12 yrs)" },
                        { id: "young_adult", label: "Young Adult (13-25)" },
                        { id: "adult", label: "Adult (26-59)" },
                        { id: "senior", label: "Senior (60+ yrs)" },
                      ].map((item) => {
                        const active = draft.personalInfo?.ageGroup === item.id;
                        return (
                          <button
                            key={item.id}
                            type="button"
                            onClick={() =>
                              setDraft((prev) => ({
                                ...prev,
                                personalInfo: { ...(prev.personalInfo ?? {}), name: prev.personalInfo?.name ?? "", activityLevel: prev.personalInfo?.activityLevel ?? "", ageGroup: item.id as UserProfile["personalInfo"]["ageGroup"] },
                              }))
                            }
                            className={`rounded-xl border p-2.5 text-xs font-semibold transition-all ${
                              active
                                ? "border-forest-700 bg-forest-700 text-white shadow-xs"
                                : "border-forest-200 bg-white text-forest-800 hover:border-forest-400"
                            }`}
                          >
                            {item.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-forest-800 mb-1.5">
                      Physical Activity Level
                    </label>
                    <div className="grid grid-cols-3 gap-2">
                      {[
                        { id: "sedentary", label: "Sedentary", desc: "Desk job / minimal exercise" },
                        { id: "moderate", label: "Moderate", desc: "3-4 days active exercise" },
                        { id: "active", label: "Highly Active", desc: "Intense daily activity" },
                      ].map((item) => {
                        const active = draft.personalInfo?.activityLevel === item.id;
                        return (
                          <button
                            key={item.id}
                            type="button"
                            onClick={() =>
                              setDraft((prev) => ({
                                ...prev,
                                personalInfo: { ...(prev.personalInfo ?? {}), name: prev.personalInfo?.name ?? "", ageGroup: prev.personalInfo?.ageGroup ?? "", activityLevel: item.id as UserProfile["personalInfo"]["activityLevel"] },
                              }))
                            }
                            className={`rounded-xl border p-3 text-left transition-all ${
                              active
                                ? "border-forest-700 bg-forest-50/80 ring-2 ring-forest-600"
                                : "border-forest-200 bg-white hover:border-forest-300"
                            }`}
                          >
                            <p className="text-xs font-bold text-ink">{item.label}</p>
                            <p className="text-[10px] text-forest-700 mt-0.5 leading-tight">{item.desc}</p>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: DIETARY LIFESTYLE */}
          {activeTab === "diet" && (
            <div className="space-y-4 animate-in fade-in duration-150">
              <div className="rounded-2xl border border-forest-100 bg-white p-5 shadow-sm">
                <h3 className="font-display text-lg font-bold text-ink flex items-center gap-2 mb-1">
                  <span>🥗</span> Dietary Lifestyle (Primary Philosophy)
                </h3>
                <p className="text-xs text-forest-700 mb-4">
                  Select your core dietary habit. NutriLens will audit FSSAI green/brown marks and screen ingredient origins accordingly.
                </p>

                <div className="grid gap-3 sm:grid-cols-2">
                  {lifestyles.map((item) => {
                    const isSelected = draft.dietaryLifestyle === item.id;
                    return (
                      <div
                        key={item.id}
                        onClick={() =>
                          setDraft((prev) => ({
                            ...prev,
                            dietaryLifestyle: isSelected ? "" : item.id,
                          }))
                        }
                        className={`cursor-pointer rounded-2xl border p-4 transition-all ${
                          isSelected
                            ? "border-forest-700 bg-forest-50/90 shadow-sm ring-2 ring-forest-600"
                            : "border-forest-200 bg-white hover:border-forest-400 hover:bg-forest-50/30"
                        }`}
                      >
                        <div className="flex items-start gap-3">
                          <span className="text-2xl mt-0.5">{item.icon}</span>
                          <div>
                            <div className="flex items-center gap-2">
                              <h4 className="text-sm font-bold text-ink">{item.label}</h4>
                              {isSelected && (
                                <span className="rounded-full bg-forest-700 px-2 py-0.5 text-[10px] font-bold text-white">
                                  Selected
                                </span>
                              )}
                            </div>
                            <p className="text-xs text-forest-700 mt-1 leading-relaxed">{item.desc}</p>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* TAB 3: ALLERGIES & CUSTOM ALLERGENS */}
          {activeTab === "allergies" && (
            <div className="space-y-4 animate-in fade-in duration-150">
              <div className="rounded-2xl border border-forest-100 bg-white p-5 shadow-sm">
                <h3 className="font-display text-lg font-bold text-ink flex items-center gap-2 mb-1">
                  <span>⚠️</span> Allergies & Hypersensitivities
                </h3>
                <p className="text-xs text-forest-700 mb-4">
                  Select common allergens to flag. Any detected ingredient or cross-contamination statement ("may contain") will trigger critical avoidance warnings.
                </p>

                <div className="grid gap-2.5 sm:grid-cols-2">
                  {allergenOptions.map((item) => {
                    const checked = (draft.allergies ?? []).includes(item.id);
                    return (
                      <div
                        key={item.id}
                        onClick={() => toggleAllergy(item.id)}
                        className={`cursor-pointer rounded-xl border p-3.5 transition-all ${
                          checked
                            ? "border-signal-amber bg-amber-50/80 shadow-xs ring-1.5 ring-signal-amber"
                            : "border-forest-200 bg-white hover:border-amber-300 hover:bg-amber-50/20"
                        }`}
                      >
                        <div className="flex items-start gap-3">
                          <span className="text-xl mt-0.5">{item.icon}</span>
                          <div className="flex-1">
                            <div className="flex items-center justify-between">
                              <p className="text-xs font-bold text-ink">{item.label}</p>
                              <span
                                className={`h-4 w-4 rounded-full border flex items-center justify-center text-[10px] ${
                                  checked
                                    ? "bg-signal-amber border-signal-amber text-white font-bold"
                                    : "border-gray-300 bg-white"
                                }`}
                              >
                                {checked ? "✓" : ""}
                              </span>
                            </div>
                            <p className="text-[11px] text-forest-700 mt-0.5 leading-snug">{item.desc}</p>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Custom Allergen Input */}
                <div className="mt-5 rounded-xl border border-dashed border-forest-300 bg-forest-50/50 p-4">
                  <h4 className="text-xs font-bold text-ink flex items-center gap-1.5">
                    <span>➕</span> Add Custom Allergen or Ingredient to Avoid
                  </h4>
                  <p className="text-[11px] text-forest-700 mt-0.5 mb-2.5">
                    Type any specific spice, fruit, seed, or additive you are allergic to (e.g. "Pineapple", "Cinnamon", "Corn Starch"):
                  </p>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={customInput}
                      onChange={(e) => setCustomInput(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addCustomAllergy())}
                      placeholder="Enter custom allergen..."
                      className="flex-1 rounded-xl border border-forest-200 bg-white px-3 py-2 text-xs text-ink focus:border-forest-600 focus:outline-hidden"
                    />
                    <button
                      type="button"
                      onClick={addCustomAllergy}
                      className="rounded-xl bg-forest-700 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-forest-800 transition-colors"
                    >
                      Add Allergen
                    </button>
                  </div>

                  {(draft.customAllergies ?? []).length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {(draft.customAllergies ?? []).map((allergy) => (
                        <span
                          key={allergy}
                          className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 border border-amber-300 px-3 py-1 text-xs font-bold text-amber-950"
                        >
                          <span>⚠️ {allergy}</span>
                          <button
                            type="button"
                            onClick={() => removeCustomAllergy(allergy)}
                            className="text-amber-800 hover:text-red-700 font-bold ml-1"
                          >
                            ×
                          </button>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: FOOD RESTRICTIONS */}
          {activeTab === "restrictions" && (
            <div className="space-y-4 animate-in fade-in duration-150">
              <div className="rounded-2xl border border-forest-100 bg-white p-5 shadow-sm">
                <h3 className="font-display text-lg font-bold text-ink flex items-center gap-2 mb-1">
                  <span>🚫</span> Food Restrictions & Additive Filters
                </h3>
                <p className="text-xs text-forest-700 mb-4">
                  Select ingredients and industrial additives you strictly want to exclude from your diet:
                </p>

                <div className="grid gap-2.5 sm:grid-cols-2">
                  {restrictions.map((item) => {
                    const checked = (draft.foodRestrictions ?? []).includes(item.id);
                    return (
                      <div
                        key={item.id}
                        onClick={() => toggleRestriction(item.id)}
                        className={`cursor-pointer rounded-xl border p-3.5 transition-all ${
                          checked
                            ? "border-signal-red bg-red-50/70 shadow-xs ring-1.5 ring-signal-red"
                            : "border-forest-200 bg-white hover:border-red-300 hover:bg-red-50/20"
                        }`}
                      >
                        <div className="flex items-start gap-3">
                          <span className="text-xl mt-0.5">{item.icon}</span>
                          <div className="flex-1">
                            <div className="flex items-center justify-between">
                              <p className="text-xs font-bold text-ink">{item.label}</p>
                              <span
                                className={`h-4 w-4 rounded-full border flex items-center justify-center text-[10px] ${
                                  checked
                                    ? "bg-signal-red border-signal-red text-white font-bold"
                                    : "border-gray-300 bg-white"
                                }`}
                              >
                                {checked ? "✕" : ""}
                              </span>
                            </div>
                            <p className="text-[11px] text-forest-700 mt-0.5 leading-snug">{item.desc}</p>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: NUTRITION GOALS */}
          {activeTab === "goals" && (
            <div className="space-y-4 animate-in fade-in duration-150">
              <div className="rounded-2xl border border-forest-100 bg-white p-5 shadow-sm">
                <h3 className="font-display text-lg font-bold text-ink flex items-center gap-2 mb-1">
                  <span>🎯</span> Nutrition & Macronutrient Goals
                </h3>
                <p className="text-xs text-forest-700 mb-4">
                  Set target thresholds. NutriLens will evaluate whether scanned food aligns with your dietary targets:
                </p>

                <div className="grid gap-2.5 sm:grid-cols-2">
                  {goals.map((item) => {
                    const checked = (draft.nutritionGoals ?? []).includes(item.id);
                    return (
                      <div
                        key={item.id}
                        onClick={() => toggleNutritionGoal(item.id)}
                        className={`cursor-pointer rounded-xl border p-3.5 transition-all ${
                          checked
                            ? "border-forest-700 bg-forest-50/90 shadow-xs ring-1.5 ring-forest-600"
                            : "border-forest-200 bg-white hover:border-forest-400 hover:bg-forest-50/30"
                        }`}
                      >
                        <div className="flex items-start gap-3">
                          <span className="text-xl mt-0.5">{item.icon}</span>
                          <div className="flex-1">
                            <div className="flex items-center justify-between">
                              <p className="text-xs font-bold text-ink">{item.label}</p>
                              <span
                                className={`h-4 w-4 rounded-full border flex items-center justify-center text-[10px] ${
                                  checked
                                    ? "bg-forest-700 border-forest-700 text-white font-bold"
                                    : "border-gray-300 bg-white"
                                }`}
                              >
                                {checked ? "✓" : ""}
                              </span>
                            </div>
                            <p className="text-[11px] text-forest-700 mt-0.5 leading-snug">{item.desc}</p>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* TAB 6: HEALTH CONSIDERATIONS */}
          {activeTab === "health" && (
            <div className="space-y-4 animate-in fade-in duration-150">
              <div className="rounded-2xl border border-forest-100 bg-white p-5 shadow-sm">
                <h3 className="font-display text-lg font-bold text-ink flex items-center gap-2 mb-1">
                  <span>🩺</span> Clinical & Health Considerations (Optional)
                </h3>
                <p className="text-xs text-forest-700 mb-4">
                  Personalized decision trees built on ICMR-NIN medical nutrition therapy standards:
                </p>

                <div className="grid gap-2.5 sm:grid-cols-2">
                  {healthItems.map((item) => {
                    const checked = (draft.healthConsiderations ?? []).includes(item.id);
                    return (
                      <div
                        key={item.id}
                        onClick={() => toggleHealth(item.id)}
                        className={`cursor-pointer rounded-xl border p-3.5 transition-all ${
                          checked
                            ? "border-signal-amber bg-amber-50/80 shadow-xs ring-1.5 ring-signal-amber"
                            : "border-forest-200 bg-white hover:border-amber-400 hover:bg-amber-50/20"
                        }`}
                      >
                        <div className="flex items-start gap-3">
                          <span className="text-xl mt-0.5">{item.icon}</span>
                          <div className="flex-1">
                            <div className="flex items-center justify-between">
                              <p className="text-xs font-bold text-ink">{item.label}</p>
                              <span
                                className={`h-4 w-4 rounded-full border flex items-center justify-center text-[10px] ${
                                  checked
                                    ? "bg-signal-amber border-signal-amber text-white font-bold"
                                    : "border-gray-300 bg-white"
                                }`}
                              >
                                {checked ? "✓" : ""}
                              </span>
                            </div>
                            <p className="text-[11px] text-forest-700 mt-0.5 leading-snug">{item.desc}</p>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* TAB 7: ANALYSIS PREFERENCES */}
          {activeTab === "preferences" && (
            <div className="space-y-4 animate-in fade-in duration-150">
              <div className="rounded-2xl border border-forest-100 bg-white p-5 shadow-sm">
                <h3 className="font-display text-lg font-bold text-ink flex items-center gap-2 mb-1">
                  <span>⚙️</span> Food Analysis Display Preferences
                </h3>
                <p className="text-xs text-forest-700 mb-4">
                  Toggle which analytical components you want highlighted in the results dashboard:
                </p>

                <div className="space-y-3">
                  {[
                    { key: "allergenAlerts", title: "Top-Level Allergen & Health Warnings", desc: "Instantly displays critical avoidance alerts at the very top of analysis" },
                    { key: "compatibilityScore", title: "Personal Food Compatibility Score", desc: "Computes a personalized 0-100% suitability rating based on your active profile" },
                    { key: "nutritionBreakdown", title: "FSSAI Traffic Light & Threshold Barometer", desc: "Displays color-coded indicators for Added Sugar, Saturated Fat, and Sodium" },
                    { key: "ingredientExplanations", title: "Plain-English Additive & INS Explanations", desc: "Explains chemical food numbers (INS codes) in understandable non-technical terms" },
                    { key: "alternatives", title: "Healthier Alternative Product Recommendations", desc: "Suggests lighter, lower-HFSS food swaps in the same product category" },
                  ].map((pref) => {
                    const isEnabled = draft.analysisPreferences?.[pref.key as keyof UserProfile["analysisPreferences"]] !== false;
                    return (
                      <div
                        key={pref.key}
                        onClick={() => togglePreference(pref.key as keyof UserProfile["analysisPreferences"])}
                        className="flex items-center justify-between p-3.5 rounded-xl border border-forest-100 bg-forest-50/40 hover:bg-forest-50 cursor-pointer transition-colors"
                      >
                        <div className="pr-4">
                          <p className="text-xs font-bold text-ink">{pref.title}</p>
                          <p className="text-[11px] text-forest-700 mt-0.5">{pref.desc}</p>
                        </div>
                        <div
                          className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-hidden ${
                            isEnabled ? "bg-forest-700" : "bg-gray-300"
                          }`}
                        >
                          <span
                            className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow-sm ring-0 transition duration-200 ease-in-out ${
                              isEnabled ? "translate-x-5" : "translate-x-0"
                            }`}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* FOOTER ACTION BAR */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-forest-200 bg-white px-6 py-4 rounded-b-3xl">
          <button
            type="button"
            onClick={handleReset}
            className="rounded-xl px-3.5 py-2 text-xs font-bold text-red-700 hover:bg-red-50 hover:text-red-900 border border-transparent hover:border-red-200 transition-colors"
          >
            ↺ Reset Preferences
          </button>

          <div className="flex items-center gap-2">
            {!isFirstVisit && (
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl px-4 py-2.5 text-xs font-bold text-forest-700 hover:bg-forest-100/60 transition-colors"
              >
                Cancel
              </button>
            )}

            <button
              type="button"
              onClick={handleSave}
              className="flex items-center gap-1.5 rounded-xl bg-forest-700 px-6 py-2.5 text-xs font-bold text-white shadow-md hover:bg-forest-800 focus:ring-2 focus:ring-forest-500 focus:ring-offset-1 transition-all hover:scale-[1.02]"
            >
              <span>✓</span>
              <span>Save & Apply Profile</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
