import { useEffect, useRef } from 'react';
import { init, use as register } from 'echarts/core';
import { BarChart, HeatmapChart, LineChart, SankeyChart, ScatterChart } from 'echarts/charts';
import {
  AriaComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  VisualMapComponent,
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import { hint, palette, panel } from './format';

register([
  BarChart,
  HeatmapChart,
  LineChart,
  SankeyChart,
  ScatterChart,
  AriaComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  VisualMapComponent,
  CanvasRenderer,
]);

export function Card({ title, note, children, action }) {
  return (
    <section className={panel}>
      <div className="flex flex-wrap gap-3 items-center justify-between mb-2">
        <h2 className="text-lg font-semibold">{title}</h2>
        {action}
      </div>
      <p className={hint}>{note}</p>
      {children}
    </section>
  );
}

export default function Chart({ option, label, height = 300, onPick }) {
  const container = useRef(null);
  const instance = useRef(null);
  useEffect(() => {
    const chart = init(container.current, null, { renderer: 'canvas' });
    instance.current = chart;
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(container.current);
    return () => {
      observer.disconnect();
      chart.dispose();
    };
  }, []);
  useEffect(() => {
    const chart = instance.current;
    const { tooltip, ...settings } = option;
    chart.setOption(
      {
        color: palette,
        textStyle: { color: '#b9c9cd', fontFamily: 'system-ui' },
        animation: !matchMedia('(prefers-reduced-motion: reduce)').matches,
        animationDuration: 480,
        aria: { enabled: true, label: { description: label } },
        tooltip: {
          confine: true,
          renderMode: 'richText',
          backgroundColor: '#131d21',
          textStyle: { color: '#efffff' },
          ...tooltip,
        },
        ...settings,
      },
      true,
    );
    if (onPick) chart.on('click', onPick);
    return () => chart.off('click');
  }, [option, label, onPick]);
  return <div role="img" aria-label={label} ref={container} className="w-full mt-3" style={{ height }} />;
}
