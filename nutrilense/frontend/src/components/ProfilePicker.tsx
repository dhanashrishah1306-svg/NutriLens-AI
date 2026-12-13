import type { ProfileOptions } from "../types";

interface Props {
  options: ProfileOptions | null;
  selected: string[];
  onChange: (ids: string[]) => void;
}

export default function ProfilePicker({ options, selected, onChange }: Props) {
  if (!options) return <p className="text-sm text-forest-700">Loading profiles…</p>;
  const toggle = (id: string) =>
    onChange(selected.includes(id) ? selected.filter((s) => s !== id) : [...selected, id]);

  const Group = ({ title, items }: { title: string; items: { id: string; label: string }[] }) => (
    <fieldset className="mb-4">
      <legend className="mb-2 text-sm font-semibold text-forest-800">{title}</legend>
      <div className="flex flex-wrap gap-2">
        {items.map((o) => {
          const on = selected.includes(o.id);
          return (
            <label
              key={o.id}
              className={`cursor-pointer select-none rounded-full border px-3 py-1.5 text-sm transition-colors focus-within:ring-2 focus-within:ring-forest-500 ${
                on ? "border-forest-700 bg-forest-700 text-white" : "border-forest-200 bg-white text-forest-800 hover:bg-forest-50"
              }`}
            >
              <input type="checkbox" className="sr-only" checked={on} onChange={() => toggle(o.id)} />
              {o.label}
            </label>
          );
        })}
      </div>
    </fieldset>
  );

  return (
    <div>
      <Group title="Health conditions and diets" items={options.conditions} />
      <Group title="Allergies" items={options.allergies} />
    </div>
  );
}
