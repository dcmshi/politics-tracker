// Only the ECharts parts this site uses. Loaded on demand by Chart.svelte.
import { BarChart, LineChart, SankeyChart, ScatterChart, TreemapChart } from 'echarts/charts';
import { AriaComponent, GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent } from 'echarts/components';
import { init, use } from 'echarts/core';
import { LabelLayout } from 'echarts/features';
import { CanvasRenderer } from 'echarts/renderers';

use([
	BarChart,
	LineChart,
	SankeyChart,
	ScatterChart,
	TreemapChart,
	AriaComponent,
	GridComponent,
	LabelLayout,
	LegendComponent,
	MarkAreaComponent,
	MarkLineComponent,
	TooltipComponent,
	CanvasRenderer
]);

export { init };
