import { useEffect, useState } from 'react';

import { CategoryChart, CityChart, SourceChart } from './components/Charts.jsx';
import FilterBar from './components/FilterBar.jsx';
import ListingsTable from './components/ListingsTable.jsx';
import StatusPanel from './components/StatusPanel.jsx';
import SummaryMetrics from './components/SummaryMetrics.jsx';
import { getDashboard, getFilterOptions } from './services/api.js';
import useApi from './useApi.js';

const NO_FILTERS = { city: '', category: '', source: '' };
const SEARCH_DELAY_MS = 300;

export default function App() {
  const [filters, setFilters] = useState(NO_FILTERS);
  const [searchText, setSearchText] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);

  const options = useApi(getFilterOptions, '');
  const dashboard = useApi(
    (signal) => getDashboard(filters, signal),
    JSON.stringify(filters),
  );

  // Wait for a pause in typing before searching.
  useEffect(() => {
    const term = searchText.trim();
    if (term === search) return undefined;
    const timer = setTimeout(() => {
      setSearch(term);
      setPage(1);
    }, SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [searchText, search]);

  function changeFilter(name, value) {
    setFilters((current) => ({ ...current, [name]: value }));
    setPage(1);
  }

  function resetFilters() {
    setFilters(NO_FILTERS);
    setSearchText('');
    setSearch('');
    setPage(1);
  }

  function reloadAll() {
    options.reload();
    dashboard.reload();
  }

  const sources = options.data?.sources ?? [];
  const canReset = Object.values(filters).some(Boolean) || searchText !== '';

  function renderContent() {
    const error = options.error || dashboard.error;
    if (error) {
      return (
        <StatusPanel title="Could not load the dashboard" onRetry={reloadAll} isError>
          {error.message}
        </StatusPanel>
      );
    }
    if (!options.data || !dashboard.data) {
      return <StatusPanel title="Loading listings…" />;
    }
    if (options.data.sources.length === 0) {
      return (
        <StatusPanel title="No listings yet" onRetry={reloadAll}>
          The database is empty. From the backend folder, run
          <code> python -m scripts.import_listings</code>, then select Retry.
        </StatusPanel>
      );
    }

    const { summary, cities, categories, sources: sourceCounts } = dashboard.data;
    return (
      <>
        <div className={dashboard.loading ? 'is-updating' : ''} aria-busy={dashboard.loading}>
          <SummaryMetrics summary={summary} />
          {summary.total_listings > 0 && (
            <div className="charts">
              <CityChart data={cities} />
              <CategoryChart data={categories} />
              <SourceChart data={sourceCounts} allSources={sources} />
            </div>
          )}
        </div>
        {summary.total_listings === 0 && !dashboard.loading ? (
          <StatusPanel title="No listings match these filters">
            Change a filter or select Reset filters.
          </StatusPanel>
        ) : (
          <ListingsTable
            filters={filters}
            search={search}
            searchText={searchText}
            page={page}
            onSearchTextChange={setSearchText}
            onPageChange={setPage}
          />
        )}
      </>
    );
  }

  return (
    <main className="page">
      <header className="page-header">
        <h1>Business Listings</h1>
        <FilterBar
          filters={filters}
          options={options.data}
          canReset={canReset}
          onChange={changeFilter}
          onReset={resetFilters}
        />
      </header>

      {sources.includes('Synthetic Sample') && (
        <p className="notice">
          Records with the source “Synthetic Sample” are fictional test data, not real
          businesses.
        </p>
      )}

      {renderContent()}

      {sources.includes('OpenStreetMap') && (
        <footer>
          Business data ©{' '}
          <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>,
          available under the{' '}
          <a href="https://opendatacommons.org/licenses/odbl/1-0/">
            Open Database Licence (ODbL) 1.0
          </a>
          .
        </footer>
      )}
    </main>
  );
}
