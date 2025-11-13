async function loadSentiment() {
    const response = await fetch('/api/analytics/sentiment');
    if (!response.ok) {
        throw new Error(`Request failed: ${response.status}`);
    }
    const data = await response.json();
    if (!data.success) {
        throw new Error(data.error || 'Unable to load sentiment analytics');
    }
    return data.data;
}

function initSentimentDonut(totals, percentages) {
    const canvas = document.getElementById('sentimentDonut');
    if (!canvas) return;

    const chart = echarts.init(canvas);
    const palette = {
        positive: '#41D1B7',
        neutral: '#737E90',
        negative: '#FF5370',
    };

    chart.setOption({
        tooltip: {
            trigger: 'item',
            formatter: '{b}<br/>Count: {c}<br/>Share: {d}%',
        },
        legend: {
            orient: 'horizontal',
            bottom: 0,
            textStyle: { color: '#E9ECEF' },
        },
        series: [
            {
                name: 'Sentiment Mix',
                type: 'pie',
                radius: ['45%', '70%'],
                avoidLabelOverlap: true,
                itemStyle: {
                    borderRadius: 12,
                    borderColor: '#0F1115',
                    borderWidth: 3,
                },
                label: {
                    show: true,
                    formatter: '{b}\n{d}%',
                    color: '#E9ECEF',
                    fontWeight: 600,
                },
                data: ['positive', 'neutral', 'negative'].map((key) => ({
                    value: totals[key],
                    name: `${key.charAt(0).toUpperCase()}${key.slice(1)} (${percentages[key]}%)`,
                    itemStyle: { color: palette[key] },
                })),
            },
        ],
    });

    window.addEventListener('resize', () => chart.resize());
}

function initSentimentTimeline(series) {
    const canvas = document.getElementById('sentimentTimeline');
    if (!canvas) return;

    const chart = echarts.init(canvas);
    chart.setOption({
        tooltip: {
            trigger: 'axis',
            formatter: (params) => {
                const item = params[0];
                return `${item.axisValue}<br/>Score: ${(item.data[1]).toFixed(2)}<br/>Samples: ${item.data[2]}`;
            },
        },
        grid: {
            left: '3%',
            right: '3%',
            top: '10%',
            bottom: '10%',
            containLabel: true,
        },
        xAxis: {
            type: 'category',
            data: series.map((item) => item.month),
            axisLabel: { color: '#ADB5BD' },
            axisLine: { lineStyle: { color: '#2A2E35' } },
        },
        yAxis: {
            type: 'value',
            min: -1,
            max: 1,
            axisLabel: { color: '#ADB5BD' },
            splitLine: { lineStyle: { color: 'rgba(255,255,255,0.06)' } },
        },
        series: [
            {
                name: 'Average Sentiment',
                type: 'bar',
                data: series.map((item) => [item.month, item.avg_compound, item.samples]),
                showBackground: true,
                backgroundStyle: {
                    color: 'rgba(138, 92, 246, 0.08)',
                },
                itemStyle: {
                    color: (params) => (params.value[1] >= 0 ? '#41D1B7' : '#FF5370'),
                    borderRadius: [8, 8, 0, 0],
                },
            },
            {
                name: 'Trendline',
                type: 'line',
                smooth: true,
                yAxisIndex: 0,
                data: series.map((item) => item.avg_compound),
                lineStyle: { width: 3, color: '#8A5CF6' },
                areaStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: 'rgba(138, 92, 246, 0.35)' },
                        { offset: 1, color: 'rgba(138, 92, 246, 0.05)' },
                    ]),
                },
                showSymbol: false,
            },
        ],
    });

    window.addEventListener('resize', () => chart.resize());
}

function setHighlight(elementId, payload, fallback) {
    const element = document.getElementById(elementId);
    if (!element) return;
    const textNode = element.querySelector('.highlight-text');
    if (!payload || !payload.text) {
        textNode.textContent = fallback;
        return;
    }
    const pieces = [];
    pieces.push(payload.text);
    if (payload.url) {
        pieces.push(`<a href="${payload.url}" target="_blank">View source</a>`);
    }
    if (payload.timestamp) {
        const date = new Date(payload.timestamp).toLocaleDateString();
        pieces.push(`<span class="highlight-date">${date}</span>`);
    }
    textNode.innerHTML = pieces.join('<br>');
}

document.addEventListener('DOMContentLoaded', async () => {
    try {
        const summary = await loadSentiment();
        initSentimentDonut(summary.totals, summary.percentages);
        initSentimentTimeline(summary.timeline);
        setHighlight('highlightPositive', summary.highlights.positive, 'No optimistic highlight yet.');
        setHighlight('highlightNegative', summary.highlights.negative, 'No critical highlight yet.');
    } catch (error) {
        console.error('Sentiment load error', error);
        const message = document.createElement('p');
        message.className = 'error-message';
        message.textContent = `Unable to load sentiment analytics. ${error.message}`;
        document.querySelector('.analytics-content')?.prepend(message);
    }
});

