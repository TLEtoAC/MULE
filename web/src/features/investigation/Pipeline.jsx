import { useState } from 'react';
import { motion as Motion, useReducedMotion } from 'framer-motion';
import { hint, modelName, number, panel, percent } from './format';

export default function Pipeline({ stages, data }) {
  const [replay, play] = useState(0);
  const reduce = useReducedMotion();
  const model = data?.report.selected;
  const ev = data?.report.evaluation[model]?.uploaded;
  const items = [
    [
      'Read behaviour',
      'Sort entries by time. Set aside labels and measure how each owner moves between transaction states.',
      data && number(data.accounts.length) + ' owners',
      'markov',
    ],
    [
      'Trace payments',
      'Pair mirrored entries, follow payment direction and measure how quickly funds move onward.',
      data && number(data.payments) + ' payments',
      'bfs',
    ],
    [
      'Score accounts',
      'Combine graph and behaviour signals. Apply the selected model and compare each score with its cutoff.',
      modelName(model),
      'bglr',
    ],
    [
      'Check results',
      'Rank alerts, select paths and compare final decisions with labels when available.',
      ev ? percent(ev.accuracy) + ' accuracy' : 'No labels supplied',
      'results',
    ],
  ];
  return (
    <section className={panel}>
      <div className="flex justify-between items-center gap-4 mb-6">
        <h2 className="text-lg font-semibold">
          {data ? 'How this run worked' : 'Processing your statement'}
        </h2>
        {data && !reduce && (
          <button className="text-teal-200 text-sm" onClick={() => play(replay + 1)}>
            Replay steps ↻
          </button>
        )}
      </div>
      <ol key={replay} className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {items.map(([title, description, result, key], i) => {
          const state = data ? 'complete' : (stages[key]?.status ?? 'pending');
          const active = state === 'running',
            done = state === 'complete';
          return (
            <Motion.li
              key={title}
              initial={reduce ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: reduce ? 0 : i * (data ? 0.38 : 0.08) }}
              className="min-w-0"
            >
              <div className="flex items-center gap-3 mb-3">
                <span
                  className={
                    'rounded-full border w-8 h-8 grid place-items-center ' +
                    (done || active ? 'text-teal-200 border-teal-300/60' : 'text-slate-400 border-white/20')
                  }
                >
                  {done ? '✓' : i + 1}
                </span>
                <div className="relative flex-1 h-px bg-white/10">
                  {(active || done) && (
                    <Motion.div
                      className="absolute h-px bg-teal-300 w-full origin-left"
                      initial={{ scaleX: reduce ? 1 : 0 }}
                      animate={{ scaleX: 1 }}
                      transition={{
                        duration: reduce ? 0 : active ? 1.2 : 0.4,
                        delay: data && !reduce ? i * 0.38 : 0,
                        repeat: active && !reduce ? Infinity : 0,
                      }}
                    />
                  )}
                </div>
              </div>
              <h3 className="font-medium mb-2">{title}</h3>
              <p className={hint}>{description}</p>
              <p className="text-sm text-teal-200 mt-3">
                {data ? result : active ? 'In progress' : done ? 'Complete' : 'Waiting'}
              </p>
            </Motion.li>
          );
        })}
      </ol>
    </section>
  );
}
