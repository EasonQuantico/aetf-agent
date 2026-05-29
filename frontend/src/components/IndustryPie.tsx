import ReactECharts from 'echarts-for-react';

interface IndustryPieProps {
  data: Record<string, number>;
  title?: string;
}

export default function IndustryPie({ data, title = '行业分布' }: IndustryPieProps) {
  const option = {
    title: { text: title, left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    series: [{
      type: 'pie',
      radius: ['35%', '65%'],
      avoidLabelOverlap: true,
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      label: { show: true, formatter: '{b}\n{d}%' },
      data: Object.entries(data).map(([name, value]) => ({ name, value })),
    }],
  };

  return <ReactECharts option={option} style={{ height: 300 }} />;
}
