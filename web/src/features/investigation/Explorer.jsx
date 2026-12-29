import { useEffect, useState } from 'react';
import Chart, { Card } from './Chart';
import { axis, grid, zoom, cyan, gold, blue, percent, number, field, hint, modelName } from './format';

function Decision({ owner: a }) {
  if (!a)
    return (
      <p className={hint}>
        External counterparty · Only payments visible in this upload are shown. No model score is available.
      </p>
    );
  const components =
    a.forest_score != null
      ? [
          ['Extra Trees', a.forest_score, 80],
          ['Nearest neighbours', a.neighbour_score, 20],
        ]
      : a.compact_score != null
        ? [
            ['Compact stack', a.compact_score, 75],
            ['Burst stack', a.burst_score, 25],
          ]
        : [];
  return (
    <Card
      title={a.bglr_pred ? 'Why this account was flagged' : 'Why this account was below the cutoff'}
      note={modelName(a.model) + ' · Review rank ' + a.review_rank}
    >
      <div className="flex flex-wrap gap-4 my-5">
        {components.map(([name, value, weight]) => (
          <div key={name} className="rounded-xl border border-white/10 px-4 py-3">
            <p className={hint}>{name}</p>
            <strong>{percent(value)}</strong> × {weight}%
          </div>
        ))}
        <div className="p-3">
          <p className={hint}>Final risk score</p>
          <b className={a.bglr_pred ? 'text-amber-300' : 'text-teal-200'}>{percent(a.risk_score)}</b>
          {a.bglr_pred ? ' ≥ ' : ' < '}
          {percent(a.threshold)} cutoff
        </div>
      </div>
      <div className="relative rounded h-2 bg-white/10 mb-4">
        <div
          className="h-full rounded"
          style={{ width: percent(a.risk_score), background: a.bglr_pred ? gold : cyan }}
        />
        <span
          className="absolute -top-1 h-4 border-l-2 border-white"
          style={{ left: percent(a.threshold) }}
        />
      </div>
      {a.feature_1 && (
        <p>
          Largest signed model terms ·{' '}
          {[1, 2, 3].map((i) => a['feature_' + i] + ' (' + number(a['contribution_' + i]) + ')').join(' · ')}
        </p>
      )}
      <p className={hint}>
        The white marker is the alert cutoff. Payment patterns below provide context for review. A score alone
        cannot establish intent.
      </p>
    </Card>
  );
}

function Movements({ id, evidence, owners, choose }) {
  const [from, start] = useState(''),
    [to, end] = useState(''),
    [direction, setDirection] = useState('All');
  const [limit, show] = useState(30);
  const [path, setPath] = useState(0);
  const [query, search] = useState('');
  const rows = evidence.payments.filter(
    ([t, s, d]) =>
      (!from || t.slice(0, 10) >= from) &&
      (!to || t.slice(0, 10) <= to) &&
      (direction === 'All' || (direction === 'Sent' ? s === id : d === id)) &&
      (s === id ? d : s).toLowerCase().includes(query.trim().toLowerCase()),
  );
  const partners = new Map(),
    dates = new Map();
  let received = 0,
    sent = 0,
    self = 0;
  for (const [t, s, d, v] of rows) {
    const day = t.slice(0, 10),
      other = s === id ? d : s;
    if (!dates.has(day)) dates.set(day, [0, 0]);
    if (s === d) {
      self += v;
      continue;
    }
    if (!partners.has(other)) partners.set(other, [0, 0, 0]);
    const k = s === id ? 1 : 0;
    partners.get(other)[k] += v;
    partners.get(other)[2]++;
    dates.get(day)[k] += v;
    if (k) sent += v;
    else received += v;
  }
  const top = [...partners]
    .sort((a, b) => b[1][0] + b[1][1] - a[1][0] - a[1][1])
    .slice(0, 10)
    .reverse();
  const days = [...dates.keys()];
  let net = 0;
  const series = [...dates.values()].map(([a, b]) => [a, -b, (net += a - b)]);
  function party(name) {
    return name === id ? (
      <strong>{name}</strong>
    ) : (
      <button className="text-teal-200 hover:underline" onClick={() => choose(name)}>
        {name} {owners.get(name)?.bglr_pred ? '· Flag' : !owners.has(name) ? '· External' : ''}
      </button>
    );
  }
  return (
    <>
      <Card
        title="Filter payments"
        note="Filters apply to the charts and ledger below. The decision and example paths use the full upload."
      >
        <div className="flex flex-wrap items-end gap-3 mt-4 text-sm">
          <label>
            From
            <input
              type="date"
              className={field + ' block [color-scheme:dark]'}
              value={from}
              onChange={(e) => start(e.target.value)}
            />
          </label>
          <label>
            Through
            <input
              type="date"
              className={field + ' block [color-scheme:dark]'}
              value={to}
              onChange={(e) => end(e.target.value)}
            />
          </label>
          <select
            aria-label="Direction"
            className={field}
            value={direction}
            onChange={(e) => setDirection(e.target.value)}
          >
            <option>All</option>
            <option>Received</option>
            <option>Sent</option>
          </select>
          <input
            type="search"
            aria-label="Counterparty"
            className={field}
            value={query}
            placeholder="Filter counterparty"
            onChange={(e) => search(e.target.value)}
          />
          <button
            className="text-teal-200 py-2"
            onClick={() => {
              start('');
              end('');
              search('');
              setDirection('All');
            }}
          >
            Reset
          </button>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 mt-6 gap-3">
          {[
            ['Received', received],
            ['Sent', sent],
            ['Net change', received - sent],
            ['Counterparties', partners.size],
          ].map(([k, v]) => (
            <div key={k}>
              <p className={hint}>{k}</p>
              <strong className="text-xl break-words">{number(v)}</strong>
            </div>
          ))}
        </div>
        {self > 0 && (
          <p className={hint}>
            Transfers to self total {number(self)} and are excluded from directional totals.
          </p>
        )}
      </Card>
      {rows.length === 0 ? (
        <p>No payments match these filters.</p>
      ) : (
        <>
          <Card
            title="Cash movement"
            note="Receipts rise above zero. Payments fall below it. The line tracks cumulative change across filtered payments, starting at zero. Opening balance is unknown."
          >
            <Chart
              label="Received, sent and cumulative net change"
              option={{
                grid,
                dataZoom: zoom,
                tooltip: { trigger: 'axis' },
                legend: { textStyle: { color: '#cbd5e1' } },
                xAxis: { type: 'category', data: days },
                yAxis: axis,
                series: ['Received', 'Sent', 'Net change'].map((name, i) => ({
                  name,
                  type: i === 2 ? 'line' : 'bar',
                  itemStyle: { color: [cyan, gold, blue][i] },
                  data: series.map((v) => v[i]),
                })),
              }}
            />
          </Card>
          {!!top.length && (
            <Card
              title="Largest counterparties"
              note="Top ten by combined amount. Select a bar or an account below to follow the money."
            >
              <Chart
                label="Received and sent by counterparty"
                height={Math.max(175, top.length * 36 + 70)}
                onPick={(p) => choose(top[p.dataIndex][0])}
                option={{
                  grid,
                  tooltip: { trigger: 'axis' },
                  legend: { textStyle: { color: '#cbd5e1' } },
                  xAxis: axis,
                  yAxis: {
                    type: 'category',
                    data: top.map((t) => t[0]),
                    axisLabel: { width: 85, overflow: 'truncate' },
                  },
                  series: ['Received', 'Sent'].map((name, i) => ({
                    name,
                    type: 'bar',
                    stack: 'total',
                    itemStyle: { color: i ? gold : cyan },
                    data: top.map((t) => t[1][i]),
                  })),
                }}
              />
            </Card>
          )}
          <Card
            title={'Payment ledger · ' + number(rows.length)}
            note="Payments are ordered by statement time. Mirrored entries count once. Select a counterparty to open its history."
          >
            <div className="overflow-auto max-h-96 mt-4">
              <table className="w-full whitespace-nowrap text-sm text-left">
                <thead className="sticky top-0 bg-[#101416] text-slate-400">
                  <tr>
                    {['Time', 'Payer', 'Recipient', 'Amount'].map((k) => (
                      <th className="py-3 pr-5" key={k}>
                        {k}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.slice(0, limit).map(([t, s, d, v], i) => (
                    <tr key={i} className="border-t border-white/10">
                      <td className="py-3 pr-5">{t}</td>
                      <td className="pr-5">{party(s)}</td>
                      <td className="pr-5">{party(d)}</td>
                      <td style={{ color: d === id ? cyan : gold }}>{number(v)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {rows.length > limit && (
              <button className="text-teal-200 my-2" onClick={() => show(limit + 100)}>
                Show 100 more
              </button>
            )}
          </Card>
        </>
      )}
      {!!evidence.paths.length && (
        <Card
          title="Follow a path"
          note={
            'Showing ' +
            evidence.paths.length +
            ' of ' +
            evidence.pathCount +
            ' selected paths. Timing and direction alone cannot prove the same funds moved onward.'
          }
          action={
            <select
              className={field}
              aria-label="Example path"
              value={path}
              onChange={(e) => setPath(+e.target.value)}
            >
              {evidence.paths.map((p, i) => (
                <option key={p.id} value={i}>
                  Path {p.id} · {p.steps.length} payments
                </option>
              ))}
            </select>
          }
        >
          {evidence.paths[path].steps.map(([t, s, d, v], i) => (
            <div
              key={i}
              className="flex gap-3 flex-wrap items-center mt-4 border-l-2 border-teal-300/40 pl-4"
            >
              <span className={hint}>
                {i + 1} · {t}
              </span>
              {party(s)} → {party(d)} <b className="ml-auto">{number(v)}</b>
            </div>
          ))}
        </Card>
      )}
    </>
  );
}

export default function Explorer({ data, run }) {
  const owners = new Map(data.accounts.map((a) => [a.account_id, a]));
  const [id, setId] = useState(() => sessionStorage.getItem('flowAccount') || data.accounts[0].account_id);
  const [history, trail] = useState([]);
  const [input, setInput] = useState('');
  const [result, setResult] = useState(null);
  function choose(next, back = false) {
    if (!next || id === next) return;
    trail(back ? history.slice(0, -1) : [...history, id]);
    setId(next);
    setInput('');
    setResult(null);
    sessionStorage.setItem('flowAccount', next);
    window.scrollTo(0, 0);
  }
  useEffect(() => {
    const controller = new AbortController();
    fetch(
      'http://localhost:5001/workspace/' +
        encodeURIComponent(run) +
        '/flows?account=' +
        encodeURIComponent(id),
      { signal: controller.signal },
    )
      .then((r) => r.json())
      .then((r) => {
        if (!controller.signal.aborted) setResult(r);
      })
      .catch(() => {
        if (!controller.signal.aborted) setResult({ error: 'Unable to load payment history.' });
      });
    return () => controller.abort();
  }, [id, run]);
  const owner = owners.get(id);
  return (
    <>
      <form
        className="flex items-center gap-3 flex-wrap"
        onSubmit={(e) => {
          e.preventDefault();
          choose(input.trim());
        }}
      >
        {!!history.length && (
          <button type="button" className="text-teal-200" onClick={() => choose(history.at(-1), true)}>
            ← Back
          </button>
        )}
        <input
          className={field}
          list="owners"
          placeholder="Enter account ID"
          aria-label="Explore account"
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <datalist id="owners">
          {data.accounts.map((a) => (
            <option value={a.account_id} key={a.account_id} />
          ))}
        </datalist>
        <button className={field}>Inspect</button>
        <a className="text-teal-200" href="#review">
          Review queue →
        </a>
      </form>
      <div className="flex items-center gap-4 flex-wrap">
        <h2 className="text-2xl font-mono break-all">{id}</h2>
        {owner?.in_bfs_chain && (
          <a
            className="ml-auto text-teal-200"
            href="#sar"
            onClick={() => sessionStorage.setItem('subject', id)}
          >
            Prepare SAR draft →
          </a>
        )}
      </div>
      {result?.error ? (
        <p role="alert">{result.error}</p>
      ) : (
        <>
          <Decision owner={owner} />
          {result ? (
            <Movements key={id} id={id} owners={owners} evidence={result} choose={choose} />
          ) : (
            <p>Reading payments…</p>
          )}
        </>
      )}
    </>
  );
}
