import { staffFetch } from '../auth/session';

export async function call(path, json) {
  const response = await staffFetch('/aml' + path, json === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(json),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw Error(data.error || 'Something went wrong. Please try again.');
  return data;
}
