const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
const TIMEOUT_MS = 15000;

async function request(path, params, signal) {
  const url = new URL(path, API_URL);
  Object.entries(params).forEach(([key, value]) => {
    if (value) url.searchParams.set(key, value);
  });

  let response;
  try {
    response = await fetch(url, {
      signal: AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)]),
    });
  } catch {
    throw new Error(`Cannot reach the API at ${API_URL}. Check that the backend is running.`);
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === 'string' ? body.detail : 'The request failed';
    throw new Error(`${detail} (HTTP ${response.status}).`);
  }
  return response.json();
}

export function getFilterOptions(signal) {
  return request('/api/dashboard/filters', {}, signal);
}

export async function getDashboard(filters, signal) {
  const [summary, cities, categories, sources] = await Promise.all(
    ['summary', 'cities', 'categories', 'sources'].map((report) =>
      request(`/api/dashboard/${report}`, filters, signal),
    ),
  );
  return { summary, cities, categories, sources };
}

export function getListings(params, signal) {
  return request('/api/listings', params, signal);
}
