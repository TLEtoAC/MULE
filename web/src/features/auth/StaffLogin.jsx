import { useEffect, useState } from 'react';
import { API } from '../safety/api';
import { ErrorText, button, input, panel } from '../safety/ui';
import { session, signOut, startSession } from './session';

export default function StaffLogin({ children }) {
  const [person, setPerson] = useState(session);
  const [form, setForm] = useState({ name: '', password: '', code: '' });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const ended = () => { setPerson(null); setError('Your session ended. Please sign in again.'); };
    window.addEventListener('staff-signed-out', ended);
    return () => window.removeEventListener('staff-signed-out', ended);
  }, []);
  const set = key => e => setForm({ ...form, [key]: e.target.value });
  async function submit(e) {
    e.preventDefault(); setError(''); setBusy(true);
    try {
      const response = await fetch(API + '/auth/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(form),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw Error(data.error || 'Sign-in failed. Please try again.');
      startSession(data);
      setForm({ name: '', password: '', code: '' });
      setPerson(data);
    } catch (err) {
      setError(err instanceof TypeError ? 'Cannot reach the server. Is the backend running?' : err.message);
      setForm(f => ({ ...f, password: '', code: '' }));
    } finally { setBusy(false); }
  }
  if (person) return <>
    {children}
    <p className="fixed bottom-3 right-4 z-40 glass rounded-full px-4 py-2 text-sm text-gray-300">
      {person.name} · {person.role} <button className="ml-3 text-[#6FFAFF]" onClick={signOut}>Sign out</button></p>
  </>;
  return <div className="mx-auto max-w-lg px-5 pt-32 pb-24">
    <form onSubmit={submit} className={panel + ' space-y-4'}>
      <h1 className="text-3xl font-semibold">Bank staff sign-in</h1>
      <label className="block">Name<input className={input + ' mt-2'} autoComplete="username" value={form.name} onChange={set('name')} /></label>
      <label className="block">Password<input type="password" className={input + ' mt-2'} autoComplete="current-password" value={form.password} onChange={set('password')} /></label>
      <label className="block">Code from your authenticator app<input className={input + ' mt-2'} inputMode="numeric" autoComplete="one-time-code" maxLength="7" value={form.code} onChange={set('code')} /></label>
      <button className={button} disabled={busy || !form.name.trim() || !form.password}>Sign in</button>
      <ErrorText message={error} />
      <p className="text-sm text-gray-400">Not bank staff? The <a className="text-[#6FFAFF]" href="#safety">Safety hub</a> needs no staff account.</p>
    </form>
  </div>;
}
