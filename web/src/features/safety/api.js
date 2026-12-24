export const API = import.meta.env.VITE_API_URL || 'http://localhost:5001';

export const rupees = n => '₹' + Number(n || 0).toLocaleString('en-IN', { maximumFractionDigits: 2 });

export async function call(path, options = {}) {
  const { json, ...rest } = options;
  const response = await fetch(API + '/public' + path, json === undefined ? rest : {
    ...rest, method: rest.method || 'POST',
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(json),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw Error(data.error || 'Something went wrong. Please try again.');
  return data;
}
