import { useState } from "react";
import type { Manual } from "../types";

const FIELDS: { key: string; label: string; unit: string }[] = [
  { key: "energy", label: "Energy", unit: "kcal" },
  { key: "protein", label: "Protein", unit: "g" },
  { key: "carbohydrate", label: "Carbohydrate", unit: "g" },
  { key: "total_sugar", label: "Total sugars", unit: "g" },
  { key: "added_sugar", label: "Added sugars", unit: "g" },
  { key: "fibre", label: "Dietary fibre", unit: "g" },
  { key: "total_fat", label: "Total fat", unit: "g" },
  { key: "saturated_fat", label: "Saturated fat", unit: "g" },
  { key: "trans_fat", label: "Trans fat", unit: "g" },
  { key: "sodium", label: "Sodium", unit: "mg" },
];

interface Props {
  busy: boolean;
  onAnalyze: (ingredients: string, manual: Manual | null, name: string) => void;
}

export default function ManualEntry({ busy, onAnalyze }: Props) {
  const [ingredients, setIngredients] = useState("");
  const [name, setName] = useState("");
  const [serving, setServing] = useState("");
  const [p100, setP100] = useState<Record<string, string>>({});
  const [pServe, setPServe] = useState<Record<string, string>>({});

  const toNums = (r: Record<string, string>) => {
    const out: Record<string, number> = {};
    for (const [k, v] of Object.entries(r)) {
      const n = parseFloat(v);
      if (!Number.isNaN(n)) out[k] = n;
    }
    return out;
  };

  const submit = () => {
    const a = toNums(p100), b = toNums(pServe);
    const hasNutrition = Object.keys(a).length + Object.keys(b).length > 0;
    const s = parseFloat(serving);
    onAnalyze(ingredients, hasNutrition ? { serving_size_g: Number.isNaN(s) ? undefined : s, per_100g: a, per_serve: b } : null, name);
  };

  const cell = "w-full rounded border border-forest-200 bg-white px-2 py-1 text-sm";
  return (
    <div>
      <label htmlFor="ing" className="block text-sm font-medium text-forest-800">Ingredient list</label>
      <textarea id="ing" rows={5} value={ingredients} onChange={(e) => setIngredients(e.target.value)}
        placeholder="Paste the ingredients exactly as printed, e.g. Refined wheat flour (maida), sugar, palmolein, emulsifiers (INS 322, 471)…"
        className="mt-1 w-full rounded-md border border-forest-200 bg-white px-3 py-2 text-sm" />

      <label htmlFor="pn2" className="mt-3 block text-sm font-medium text-forest-800">Product name (optional)</label>
      <input id="pn2" value={name} onChange={(e) => setName(e.target.value)} className="mt-1 w-full rounded-md border border-forest-200 bg-white px-3 py-2 text-sm" />

      <h3 className="mt-5 text-sm font-semibold text-forest-800">Nutrition table (leave blank what is not printed)</h3>
      <label htmlFor="serve" className="mt-2 block text-sm text-forest-800">Serving size (g)</label>
      <input id="serve" inputMode="decimal" value={serving} onChange={(e) => setServing(e.target.value)} className={cell + " max-w-[8rem]"} />

      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[320px] text-left text-sm">
          <thead>
            <tr className="border-b-2 border-ink">
              <th className="py-1 pr-2 font-semibold">Nutrient</th>
              <th className="px-1 py-1 font-semibold">Per 100 g</th>
              <th className="px-1 py-1 font-semibold">Per serve</th>
            </tr>
          </thead>
          <tbody>
            {FIELDS.map((f) => (
              <tr key={f.key} className="border-b border-forest-100">
                <td className="py-1 pr-2">{f.label} <span className="text-forest-600">({f.unit})</span></td>
                <td className="px-1 py-1"><input aria-label={`${f.label} per 100 g`} inputMode="decimal" className={cell}
                  value={p100[f.key] ?? ""} onChange={(e) => setP100({ ...p100, [f.key]: e.target.value })} /></td>
                <td className="px-1 py-1"><input aria-label={`${f.label} per serve`} inputMode="decimal" className={cell}
                  value={pServe[f.key] ?? ""} onChange={(e) => setPServe({ ...pServe, [f.key]: e.target.value })} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <button type="button" disabled={busy || (!ingredients.trim() && !Object.keys(toNums(p100)).length && !Object.keys(toNums(pServe)).length)}
        onClick={submit}
        className="mt-4 w-full rounded-md bg-forest-800 px-4 py-3 text-base font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50 hover:bg-forest-900">
        {busy ? "Analysing…" : "Analyse these values"}
      </button>
    </div>
  );
}
