import { useState } from 'react';
import Chart, { Card } from './Chart';
import { axis, grid, zoom, cyan, gold, violet, blue, number, percent, inspect, hint, field } from './format';

export default function Portfolio({ data }) {
  const [count, setCount] = useState(false);
  const { days, hours, routes } = data.flows;
  const groups = { Flagged: gold, Unflagged: cyan, External: violet };
  const links = routes
    .filter((r) => r[count ? 3 : 2] > 0)
    .map(([s, d, v, n]) => ({
      source: 'From ' + s,
      target: 'To ' + d,
      value: count ? n : v,
    }));
  const nodes = [...new Set(links.flatMap((l) => [l.source, l.target]))].map((name) => ({
    name,
    itemStyle: { color: groups[name.split(' ')[1]] },
  }));
  const values = hours.map(([h, d, v, n]) => [h, d, count ? n : v]);
  const buckets = Array.from({ length: 10 }, () => [0, 0]);
  for (const a of data.accounts) buckets[Math.min(9, Math.floor(a.risk_score * 10))][+a.bglr_pred]++;
  const unit = count ? 'Payments' : 'Amount';
  return (
    <>
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <h2 className="text-2xl font-semibold">Money movement</h2>
        <select
          className={field}
          aria-label="Payment measure"
          value={unit}
          onChange={(e) => setCount(e.target.value === 'Payments')}
        >
          <option>Amount</option>
          <option>Payments</option>
        </select>
      </div>
      <Card
        title="Who paid whom"
        note="Payers on the left, recipients on the right. Wider bands represent larger totals. External parties have no statement of their own."
      >
        {links.length ? (
          <Chart
            label={unit + ' between account groups'}
            option={{
              series: [
                {
                  type: 'sankey',
                  left: 8,
                  right: 8,
                  top: 14,
                  bottom: 14,
                  nodeWidth: 12,
                  nodeGap: 22,
                  draggable: false,
                  data: nodes,
                  links,
                  lineStyle: { color: 'gradient', opacity: 0.4 },
                  emphasis: { focus: 'adjacency' },
                  levels: [
                    { depth: 0, label: { position: 'right' } },
                    { depth: 1, label: { position: 'left' } },
                  ],
                  label: { color: '#fff', textBorderWidth: 3, textBorderColor: '#11191b' },
                },
              ],
            }}
          />
        ) : (
          <p>No positive amounts. Switch to payments to see counts.</p>
        )}
        <details className={hint}>
          <summary className="cursor-pointer text-teal-200">View exact totals</summary>
          {routes.map(([s, d, v, n]) => (
            <p key={s + d}>
              {s} → {d} · {number(v)} · {number(n)} payments
            </p>
          ))}
        </details>
      </Card>
      <Card
        title="Payment history"
        note="Active dates in statement time. Drag the lower handles to zoom. Select legend entries to isolate flows."
      >
        <Chart
          label={unit + ' by active date'}
          option={{
            grid,
            dataZoom: zoom,
            legend: { textStyle: { color: '#cbd5e1' } },
            tooltip: { trigger: 'axis' },
            xAxis: { type: 'category', data: days.map((r) => r[0]) },
            yAxis: axis,
            series: (count ? ['Payments'] : ['From external', 'Between owners', 'To external']).map(
              (name, i) => ({
                name,
                type: 'bar',
                stack: 'amount',
                data: days.map((r) => r[count ? 4 : i + 1]),
              }),
            ),
          }}
        />
      </Card>
      <div className="grid lg:grid-cols-2 gap-5">
        <Card
          title="Activity by weekday and hour"
          note={unit + ' across all weeks. Blank cells have no payments.'}
        >
          <Chart
            label={unit + ' by hour and weekday'}
            option={{
              grid: { ...grid, top: 10, bottom: 58 },
              xAxis: { type: 'category', data: Array.from({ length: 24 }, (_, i) => String(i)) },
              yAxis: {
                type: 'category',
                inverse: true,
                data: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
              },
              visualMap: {
                min: 0,
                max: Math.max(1, ...values.map((v) => v[2])),
                orient: 'horizontal',
                left: 'center',
                bottom: 0,
                text: ['High', 'Low'],
                textStyle: { color: '#cbd5e1' },
                inRange: { color: ['#162f39', '#217385', cyan] },
              },
              tooltip: {
                formatter: (p) =>
                  ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][p.value[1]] +
                  ' ' +
                  p.value[0] +
                  ':00 · ' +
                  number(p.value[2]),
              },
              series: [
                { type: 'heatmap', data: values, itemStyle: { borderColor: '#101416', borderWidth: 2 } },
              ],
            }}
          />
        </Card>
        <Card
          title="Score distribution"
          note="Owners grouped by score in ten percentage-point bands. Amber shows actual alerts."
        >
          <Chart
            label="Owner counts by risk score"
            option={{
              grid,
              tooltip: { trigger: 'axis' },
              legend: { textStyle: { color: '#cbd5e1' } },
              xAxis: { type: 'category', data: buckets.map((_, i) => i * 10 + '–' + (i + 1) * 10 + '%') },
              yAxis: axis,
              series: ['Unflagged', 'Flagged'].map((name, i) => ({
                name,
                type: 'bar',
                stack: 'owners',
                itemStyle: { color: groups[name] },
                data: buckets.map((b) => b[i]),
              })),
            }}
          />
        </Card>
      </div>
      <Card
        title="Turnover and risk"
        note="Each dot is an owner. Select a dot to inspect its payments. The horizontal axis shows statement inflow plus outflow, the vertical axis shows risk score."
      >
        <Chart
          label="Risk score versus turnover"
          onPick={(p) => inspect(p.data[2])}
          option={{
            grid,
            dataZoom: zoom,
            xAxis: axis,
            yAxis: { ...axis, max: 1, axisLabel: { formatter: (v) => Math.round(v * 100) + '%' } },
            tooltip: { formatter: (p) => p.data[2] + ' · ' + number(p.data[0]) + ' · ' + percent(p.data[1]) },
            series: [false, true].map((flag) => ({
              type: 'scatter',
              symbolSize: flag ? 10 : 7,
              itemStyle: { color: flag ? gold : blue },
              data: data.accounts
                .filter((a) => a.bglr_pred === flag)
                .map((a) => [a.inflow + a.outflow, a.risk_score, a.account_id]),
            })),
          }}
        />
        <a className="text-teal-200" href="#review">
          Browse all owners in the review queue →
        </a>
      </Card>
    </>
  );
}
