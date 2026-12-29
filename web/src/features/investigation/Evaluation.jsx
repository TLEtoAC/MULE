import Chart, { Card } from './Chart';
import { axis, grid, percent, number, modelName, hint, panel, gold } from './format';

const metrics = [
  ['accuracy', 'Accuracy', 'Share of correct decisions'],
  ['precision', 'Precision', 'Share of flags labelled mule'],
  ['recall', 'Recall', 'Share of labelled mules caught'],
  ['specificity', 'Specificity', 'Share of normal owners cleared'],
  ['npv', 'Negative predictive value', 'Share of unflagged owners labelled normal'],
  ['f1', 'F1', 'Balances precision and recall'],
  ['f2', 'F2', 'Gives recall more weight'],
  ['balanced_accuracy', 'Balanced accuracy', 'Mean of recall and specificity'],
  ['average_precision', 'Average precision', 'Precision across recall levels'],
  ['roc_auc', 'ROC AUC', 'How well the scores rank the two classes'],
  ['brier', 'Brier score', 'Mean squared score error · lower is better'],
  ['fpr', 'False positive rate', 'Share of normal owners flagged'],
  ['fnr', 'False negative rate', 'Share of mules missed'],
  ['prevalence', 'Labelled mule rate', 'Share of owners labelled mule'],
  ['alert_rate', 'Alert rate', 'Share of owners flagged'],
];

function Curve({ title, x, y, values, baseline }) {
  const scale = { ...axis, min: 0, max: 1, axisLabel: { formatter: (v) => Math.round(v * 100) + '%' } };
  return (
    <Card title={title} note={'Horizontal · ' + x + '   /   Vertical · ' + y}>
      <Chart
        height={250}
        label={title}
        option={{
          grid: { ...grid, top: 15 },
          xAxis: scale,
          yAxis: scale,
          tooltip: {
            formatter: (p) =>
              x +
              ' ' +
              percent(p.value[0]) +
              '\n' +
              y +
              ' ' +
              percent(p.value[1]) +
              (p.value[2] ? '\n' + p.value[2] + ' owners' : ''),
          },
          series: [
            { type: 'line', data: values, showSymbol: title === 'Calibration', symbolSize: 8 },
            {
              type: 'line',
              data: baseline,
              silent: true,
              showSymbol: false,
              lineStyle: { type: 'dashed', color: '#778890' },
            },
          ],
        }}
      />
    </Card>
  );
}

export default function Evaluation({ data }) {
  const { evaluation, selected } = data.report;
  const routing = evaluation.routing;
  const ev = evaluation[selected];
  const m = ev?.uploaded ?? ev?.held_out;
  return (
    <>
      <Card title={modelName(selected)} note={routing?.reason || 'Saved source classifier'}>
        <p className="mt-3">
          Decision cutoff · {percent(data.accounts[0]?.threshold)}{' '}
          {routing?.route === 'original_ensemble'
            ? '· Bounded Otsu'
            : routing?.route === 'experiment_32'
              ? '· Fixed threshold'
              : ''}
        </p>
        {routing?.signature && routing.route !== 'legacy' && (
          <details className="mt-4">
            <summary className="text-teal-200 cursor-pointer">Why this model was selected</summary>
            <p className={hint}>
              With at least 30 owners, all four measures must fall inside the Model B ranges. Otherwise the
              router selects Model A. Smaller batches use the source classifier.
            </p>
            <div className="overflow-auto">
              <table className="text-left text-sm w-full whitespace-nowrap">
                <thead>
                  <tr>
                    {['Batch measure', 'Observed', 'Model B range', 'Result'].map((k) => (
                      <th key={k} className="py-3 pr-5">
                        {k}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {[
                    'Distinct partners ÷ owners',
                    'Median partner count',
                    'Median entries',
                    'Internal payment share',
                  ].map((name, i) => {
                    const [lo, hi] = routing.bounds.map((b) => b[i]),
                      v = routing.signature[i],
                      inside = v >= lo && v <= hi;
                    const fmt =
                      i === 3 ? percent : (n) => n.toLocaleString(undefined, { maximumFractionDigits: 5 });
                    return (
                      <tr key={name} className="border-t border-white/10">
                        <td className="pr-5 py-2">{name}</td>
                        <td className="pr-5">{fmt(v)}</td>
                        <td className="pr-5">
                          {fmt(lo)} – {fmt(hi)}
                        </td>
                        <td style={{ color: inside ? '#63e6da' : gold }}>{inside ? 'Inside' : 'Outside'}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </details>
        )}
      </Card>
      {!m ? (
        <section className={panel}>
          <h2>Accuracy unavailable</h2>
          <p className={hint}>
            This file has no evaluation labels. Include a consistent label for each owner to measure errors.
            Scores and flag counts alone cannot establish accuracy.
          </p>
        </section>
      ) : (
        <>
          <Card
            title={'Decision outcomes · ' + number(m.accounts) + ' owners'}
            note={
              ev.uploaded
                ? 'Labels were set aside until scoring finished. These results describe this upload only. Use independent data to assess performance on new populations.'
                : 'Held-out accounts only.'
            }
          >
            <div className="grid grid-cols-[auto_1fr_1fr] text-center items-center gap-2 mt-5 text-sm">
              <span />
              <span>Flagged</span>
              <span>Unflagged</span>
              {['Mule', 'Normal'].map((name, i) => (
                <div key={name} className="contents">
                  <span>
                    Label
                    <br />
                    {name}
                  </span>
                  {(i
                    ? [
                        ['fp', 'False alarms'],
                        ['tn', 'Correct clears'],
                      ]
                    : [
                        ['tp', 'Correct flags'],
                        ['fn', 'Misses'],
                      ]
                  ).map(([key, label]) => (
                    <div
                      key={key}
                      className={
                        'rounded-xl p-3 ' +
                        (key[0] === 't' ? 'bg-teal-400/10 text-teal-200' : 'bg-amber-400/10 text-amber-200')
                      }
                    >
                      <b className="block text-xl">{number(m[key])}</b>
                      {label} · {key.toUpperCase()}
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </Card>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {metrics
              .filter(([key]) => key in m)
              .map(([key, title, desc]) => (
                <div key={key} className={panel}>
                  <p>{title}</p>
                  <b className="text-teal-200 text-2xl">
                    {key === 'brier' ? m[key].toFixed(5) : percent(m[key])}
                  </b>
                  <p className={hint}>{desc}</p>
                </div>
              ))}
          </div>
          <p className={hint}>
            A dash means the denominator or a required class is missing. Curves use up to 300 display points.
            Metrics use every evaluated owner.
          </p>
          {m.roc && (
            <div className="grid lg:grid-cols-2 gap-4">
              <Curve
                title="ROC curve"
                x="False positive rate"
                y="Recall"
                values={m.roc}
                baseline={[
                  [0, 0],
                  [1, 1],
                ]}
              />
              <Curve
                title="Precision–recall"
                x="Recall"
                y="Precision"
                values={m.pr}
                baseline={[
                  [0, m.prevalence],
                  [1, m.prevalence],
                ]}
              />
            </div>
          )}
          {m.calibration && (
            <>
              <Curve
                title="Calibration"
                x="Mean score"
                y="Observed mule rate"
                values={m.calibration}
                baseline={[
                  [0, 0],
                  [1, 1],
                ]}
              />
              <p className={hint}>
                Each point groups scores in a ten-point band. The diagonal represents perfect agreement. Small
                groups can fluctuate sharply. Treat risk scores as ranking signals.
              </p>
            </>
          )}
        </>
      )}
    </>
  );
}
