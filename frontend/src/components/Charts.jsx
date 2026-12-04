import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const BAR_COLOR = '#257de0';
// Colour-blind-checked order. A source keeps its colour when filters change.
const SOURCE_COLORS = [
  '#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647',
];
const OTHER_COLOR = '#8a94a6';
const AXIS_TICK = { fill: '#556174', fontSize: 12 };
const VALUE_LABEL = { fill: '#1f2937', fontSize: 12 };
const CITY_LIMIT = 15;
const CITY_SLOT_WIDTH = 78;
const MAX_CITY_LABEL_LENGTH = 14;
const CATEGORY_ROW_HEIGHT = 28;
const CATEGORY_VIEW_HEIGHT = 360; // matches .scroll-y in styles.css
const MAX_LABEL_LENGTH = 20;

const shorten = (text, limit = MAX_LABEL_LENGTH) =>
  text.length > limit ? `${text.slice(0, limit - 1)}…` : text;

const formatCount = (value) => value.toLocaleString('en-IN');
const sumCounts = (rows) => rows.reduce((sum, row) => sum + row.count, 0);

const tooltip = (
  <Tooltip formatter={(value) => [value, 'Listings']} cursor={{ fill: '#eef2f7' }} />
);

function ChartCard({ title, className = '', children }) {
  return (
    <section className={`surface chart ${className}`}>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

export function CityChart({ data }) {
  // The API returns the largest first. Hundreds of columns cannot be read, so only the
  // top ones are drawn and the note states how many listings are outside the chart.
  const shown = data.slice(0, CITY_LIMIT);
  const rest = data.slice(CITY_LIMIT);
  const title =
    rest.length > 0
      ? `Listings by city (top ${shown.length} of ${formatCount(data.length)})`
      : `Listings by city (${data.length})`;

  return (
    <ChartCard title={title} className="chart-wide">
      {/* On narrow screens the chart scrolls sideways instead of dropping labels. */}
      <div className="scroll-x">
        <div style={{ minWidth: shown.length * CITY_SLOT_WIDTH }}>
          <ResponsiveContainer width="100%" height={290}>
            <BarChart data={shown} margin={{ top: 20, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="#e5e9f0" />
              <XAxis
                dataKey="name"
                interval={0}
                height={40}
                tick={AXIS_TICK}
                tickLine={false}
                tickFormatter={(name) => shorten(name, MAX_CITY_LABEL_LENGTH)}
              />
              <YAxis allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} width={40} />
              {tooltip}
              <Bar dataKey="count" fill={BAR_COLOR} radius={[4, 4, 0, 0]} maxBarSize={44} isAnimationActive={false}>
                <LabelList dataKey="count" position="top" {...VALUE_LABEL} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      {rest.length > 0 && (
        <p className="chart-note">
          Not shown: {formatCount(rest.length)} smaller {rest.length === 1 ? 'city' : 'cities'} with{' '}
          {formatCount(sumCounts(rest))} of {formatCount(sumCounts(data))} listings. Use the City
          filter to view any of them.
        </p>
      )}
    </ChartCard>
  );
}

export function CategoryChart({ data }) {
  return (
    <ChartCard title={`Listings by category (${data.length})`}>
      {/* Every category is drawn; a long list scrolls inside the card. */}
      <div className="scroll-y">
        <ResponsiveContainer width="100%" height={data.length * CATEGORY_ROW_HEIGHT + 16}>
          <BarChart data={data} layout="vertical" margin={{ top: 4, right: 40, left: 0, bottom: 4 }}>
            <XAxis type="number" hide />
            <YAxis
              type="category"
              dataKey="name"
              interval={0}
              width={140}
              tick={AXIS_TICK}
              tickLine={false}
              tickFormatter={(name) => shorten(name)}
            />
            {tooltip}
            <Bar dataKey="count" fill={BAR_COLOR} radius={[0, 4, 4, 0]} barSize={16} isAnimationActive={false}>
              <LabelList dataKey="count" position="right" {...VALUE_LABEL} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      {data.length * CATEGORY_ROW_HEIGHT > CATEGORY_VIEW_HEIGHT && (
        <p className="chart-note">Largest first. Scroll to see all {data.length} categories.</p>
      )}
    </ChartCard>
  );
}

/** Keep the largest sources and combine the rest, so colours are never reused. */
function toSlices(data, allSources) {
  const limit = SOURCE_COLORS.length;
  const shown = data.length > limit ? data.slice(0, limit - 1) : data;
  const slices = shown.map((row) => ({
    ...row,
    fill: SOURCE_COLORS[allSources.indexOf(row.name) % limit] ?? OTHER_COLOR,
  }));
  const rest = data.slice(shown.length);
  if (rest.length > 0) {
    const count = sumCounts(rest);
    slices.push({ name: `Other (${rest.length} sources)`, count, fill: OTHER_COLOR });
  }
  return slices;
}

export function SourceChart({ data, allSources }) {
  const slices = toSlices(data, allSources);
  const total = sumCounts(data);

  return (
    <ChartCard title="Listings by source">
      <ResponsiveContainer width="100%" height={220}>
        <PieChart>
          <Pie
            data={slices}
            dataKey="count"
            nameKey="name"
            innerRadius={60}
            outerRadius={95}
            stroke="#ffffff"
            strokeWidth={slices.length > 1 ? 2 : 0}
            isAnimationActive={false}
          />
          <Tooltip formatter={(value, name) => [`${value} listings`, name]} />
        </PieChart>
      </ResponsiveContainer>
      <ul className="legend">
        {slices.map((slice) => (
          <li key={slice.name}>
            <span className="swatch" style={{ background: slice.fill }} />
            <span className="legend-name">{slice.name}</span>
            <span>
              {slice.count} ({((slice.count / total) * 100).toFixed(1)}%)
            </span>
          </li>
        ))}
      </ul>
    </ChartCard>
  );
}
