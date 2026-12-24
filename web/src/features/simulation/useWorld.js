import { useCallback, useEffect, useRef, useState } from 'react';
import { API } from '../safety/api';

export async function post(path, json = {}) {
  const response = await fetch(API + '/sim' + path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(json),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw Object.assign(Error(data.error || 'Something went wrong. Please try again.'), { status: response.status });
  return data;
}

export const time = value => new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

const KEY = 'simulation';

/** One simulated world shared by the Bank and RBI pages. Time moves only while this page is running. */
export function useWorld(view, pause = false) {
  const [state, setState] = useState(null);
  const [error, setError] = useState('');
  const [speed, setSpeed] = useState(0);
  const busy = useRef(Promise.resolve());
  const waiting = useRef([]);
  // Send requests one after another, so an older reply never replaces a newer one.
  const send = useCallback(job => {
    const next = busy.current.then(job).then(data => { setState(data); setError(''); return data; })
      .catch(e => { setSpeed(0); setError(e instanceof TypeError ? 'Cannot reach the server. Is the backend running?' : e.message); });
    busy.current = next;
    return next;
  }, []);

  const restart = useCallback(options => {
    setSpeed(0);
    return send(async () => {
      const data = await post('/worlds', { seed: Math.floor(Math.random() * 100000), ...options, view });
      sessionStorage.setItem(KEY, data.id);
      return data;
    });
  }, [send, view]);

  useEffect(() => {
    send(async () => {
      const id = sessionStorage.getItem(KEY);
      if (id) {
        try { return await post(`/worlds/${id}/step`, { ticks: 0, view }); }
        catch (e) { if (e.status !== 404) throw e; }
      }
      const data = await post('/worlds', { seed: 1, view });
      sessionStorage.setItem(KEY, data.id);
      return data;
    });
  }, [send, view]);

  const id = state?.id;
  const step = useCallback((ticks, options) => send(() => post(`/worlds/${id}/step`, { ticks, ...options, view })), [send, id, view]);
  const act = useCallback((caseId, action) => send(() => post(`/worlds/${id}/cases/${caseId}/${action}`, { view })), [send, id, view]);
  useEffect(() => {
    if (!speed || !id) return;
    let timer, stopped = false;
    const loop = async () => {
      const before = Math.max(0, ...waiting.current);
      const data = await step(speed, { pause });
      if (data) waiting.current = data.waiting.map(w => w.id);
      // The server stops at the first new case, so the officer gets the full time to decide.
      const fresh = pause && data && !data.autopilot && Math.max(0, ...waiting.current) > before;
      if (data?.finished || fresh) setSpeed(0);
      else if (!stopped) timer = setTimeout(loop, 1000);
    };
    timer = setTimeout(loop, 300);
    return () => { stopped = true; clearTimeout(timer); };
  }, [speed, id, step, pause]);

  return { state, error, speed, setSpeed, step, act, restart };
}
