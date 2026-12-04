const FILTERS = [
  { name: 'city', label: 'City', optionsKey: 'cities', all: 'All cities' },
  { name: 'category', label: 'Category', optionsKey: 'categories', all: 'All categories' },
  { name: 'source', label: 'Source', optionsKey: 'sources', all: 'All sources' },
];

export default function FilterBar({ filters, options, canReset, onChange, onReset }) {
  return (
    <div className="filters">
      {FILTERS.map(({ name, label, optionsKey, all }) => (
        <label key={name}>
          {label}
          <select
            name={name}
            value={filters[name]}
            disabled={!options}
            onChange={(event) => onChange(name, event.target.value)}
          >
            <option value="">{all}</option>
            {options?.[optionsKey].map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
      ))}
      <button type="button" onClick={onReset} disabled={!canReset}>
        Reset filters
      </button>
    </div>
  );
}
