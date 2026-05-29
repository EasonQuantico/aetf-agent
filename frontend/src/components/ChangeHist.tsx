import ReactECharts from 'echarts-for-react';

interface ChangeHistProps {
  data: number[];
  title?: string;
}

export default function ChangeHist({ data, title = '涨跌幅分布' }: ChangeHistProps) {
  const bins = [
    { min: -Infinity, max: -10, label: '<-10%', color: '#2E7D32' },
    { min: -10, max: -5, label: '-10~-5%', color: '#43A047' },
    { min: -5, max: -3, label: '-5~-3%', color: '#66BB6A' },
    { min: -3, max: 0, label: '-3~0%', color: '#A5D6A7' },
    { min: 0, max: 0, label: '0%', color: '#ffffff' },
    { min: 0, max: 3, label: '0~3%', color: '#EF9A9A' },
    { min: 3, max: 5, label: '3~5%', color: '#EF5350' },
    { min: 5, max: 10, label: '5~10%', color: '#E53935' },
    { min: 10, max: Infinity, label: '>10%', color: '#C62828' },
  ];

  const counts = bins.map(bin => ({
    ...bin,
    count: bin.label === '0%'
      ? data.filter(v => v === 0).length
      : bin.label === '-3~0%'
        ? data.filter(v => v > bin.min && v < 0).length
        : data.filter(v => v > bin.min && v <= bin.max).length,
  }));

  const option = {
    title: { text: title, left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'category',
      data: counts.map(c => c.label),
      axisLabel: { rotate: 45, fontSize: 11 },
    },
    yAxis: { type: 'value', name: '数量' },
    series: [{
      type: 'bar',
      data: counts.map(c => ({
        value: c.count,
        itemStyle: { color: c.color },
      })),
      barWidth: '60%',
    }],
  };

  return <ReactECharts option={option} style={{ height: 300 }} />;
}
