export const cyan = '#63e6da',
  gold = '#ffb968',
  violet = '#ac9bff',
  blue = '#6aaaff';
export const palette = [cyan, violet, gold, blue];
export const number = (n) => n.toLocaleString(undefined, { maximumFractionDigits: 2 });
export const percent = (n) => (n == null ? '—' : (100 * n).toFixed(2) + '%');
export const compact = (n) => new Intl.NumberFormat('en', { notation: 'compact' }).format(n);
export const panel = 'border border-white/10 bg-[#101416] rounded-2xl p-4 sm:p-6 min-w-0';
export const field = 'bg-black/40 text-sm rounded-lg border border-white/20 px-3 py-2 min-w-0';
export const hint = 'text-sm text-slate-400 leading-relaxed';
export const grid = { left: 12, right: 22, top: 46, bottom: 32, containLabel: true };
export const axis = {
  type: 'value',
  splitLine: { lineStyle: { color: '#243034' } },
  axisLabel: { formatter: compact },
};
export const zoom = [
  {
    type: 'slider',
    height: 16,
    bottom: 4,
    borderColor: '#304146',
    brushSelect: false,
    fillerColor: '#63e6da30',
    textStyle: { color: '#cbd5e1' },
  },
];
export const modelName = (id) =>
  ({ original_ensemble: 'Model A · Original ensemble', experiment_32: 'Model B · Experiment 32' })[id] ?? id;
export function inspect(id) {
  sessionStorage.setItem('flowAccount', id);
  window.location.hash = 'flows';
}
