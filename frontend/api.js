/** Generic REST transport only. No SCEMS endpoint is assumed until TV2 publishes a contract. */
export async function requestJson(path, { baseUrl = window.SCEMS_API_BASE_URL, signal } = {}) {
  if (!baseUrl) throw new Error('API base URL chưa được cấu hình.');
  const response = await fetch(new URL(path, baseUrl), {
    headers: { Accept: 'application/json' },
    signal,
  });
  if (!response.ok) throw new Error(`API trả về HTTP ${response.status}.`);
  return response.json();
}

export function getApiAvailability() {
  return Boolean(window.SCEMS_API_BASE_URL);
}
