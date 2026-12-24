import { API } from '../safety/api';

const KEY = 'staff-session';
export const session = () => { try { return JSON.parse(sessionStorage.getItem(KEY)); } catch { return null; } };
export const startSession = value => sessionStorage.setItem(KEY, JSON.stringify(value));

/** Call a bank endpoint as the signed-in staff member. A 401 returns the user to the sign-in form. */
export async function staffFetch(path, options = {}) {
  const response = await fetch(API + path, {
    ...options, headers: { ...options.headers, Authorization: 'Bearer ' + (session()?.token || '') },
  });
  if (response.status === 401) {
    sessionStorage.removeItem(KEY);
    window.dispatchEvent(new Event('staff-signed-out'));
  }
  return response;
}

export async function signOut() {
  await staffFetch('/auth/logout', { method: 'POST' }).catch(() => {});
  // Leave no account IDs or review notes behind on a shared computer.
  sessionStorage.clear();
  window.location.reload();
}
