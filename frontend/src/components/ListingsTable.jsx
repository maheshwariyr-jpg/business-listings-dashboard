import { getListings } from '../services/api.js';
import useApi from '../useApi.js';

const PAGE_SIZE = 20;
const COLUMNS = ['Business name', 'Category', 'City', 'Address', 'Phone', 'Source'];

export default function ListingsTable({
  filters,
  search,
  searchText,
  page,
  onSearchTextChange,
  onPageChange,
}) {
  const params = { ...filters, search, page, page_size: PAGE_SIZE };
  const { data, error, loading, reload } = useApi(
    (signal) => getListings(params, signal),
    JSON.stringify(params),
  );

  function renderResults() {
    if (error) {
      return (
        <div className="table-message" role="alert">
          <p>{error.message}</p>
          <button type="button" onClick={reload}>
            Retry
          </button>
        </div>
      );
    }
    if (!data) return <p className="table-message">Loading listings…</p>;
    // While a new search or filter loads, the previous result is not worth explaining.
    if (loading && data.items.length === 0) {
      return <p className="table-message">Loading listings…</p>;
    }
    if (data.total === 0) {
      return (
        <p className="table-message">
          {search ? 'No business names match this search.' : 'No listings match these filters.'}
        </p>
      );
    }
    // The data can shrink while someone is on a later page.
    if (data.items.length === 0) {
      return (
        <div className="table-message">
          <p>This page has no results any more.</p>
          <button type="button" onClick={() => onPageChange(1)}>
            Go to first page
          </button>
        </div>
      );
    }

    const totalPages = Math.ceil(data.total / data.page_size);
    const first = (data.page - 1) * data.page_size + 1;
    const last = first + data.items.length - 1;

    return (
      <div className={loading ? 'is-updating' : ''} aria-busy={loading}>
        <div className="scroll-x" tabIndex={0} role="region" aria-label="Listings table">
          <table>
            <thead>
              <tr>
                {COLUMNS.map((column) => (
                  <th key={column} scope="col">
                    {column}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.items.map((listing) => (
                <tr key={listing.id}>
                  <td className="name">{listing.business_name}</td>
                  <td>{listing.category}</td>
                  <td>{listing.city}</td>
                  <td className="address">{listing.address}</td>
                  <td className="phone">
                    {listing.phone ?? <span className="muted">Not available</span>}
                  </td>
                  <td>{listing.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <nav className="pagination" aria-label="Pagination">
          <span role="status">
            Showing {first}–{last} of {data.total} results
          </span>
          <div>
            <button type="button" disabled={loading || page <= 1} onClick={() => onPageChange(page - 1)}>
              Previous
            </button>
            <span>
              Page {data.page} of {totalPages}
            </span>
            <button
              type="button"
              disabled={loading || page >= totalPages}
              onClick={() => onPageChange(page + 1)}
            >
              Next
            </button>
          </div>
        </nav>
      </div>
    );
  }

  return (
    <section className="surface listings">
      <div className="listings-header">
        <h2>Listings</h2>
        <label>
          Search business name
          <input
            type="search"
            value={searchText}
            maxLength={255}
            placeholder="e.g. bakery"
            onChange={(event) => onSearchTextChange(event.target.value)}
          />
        </label>
      </div>
      {renderResults()}
    </section>
  );
}
