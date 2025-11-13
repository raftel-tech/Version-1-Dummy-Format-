async function loadTrendData() {
    const response = await fetch('/api/analytics/trends');
    if (!response.ok) {
        throw new Error(`Request failed: ${response.status}`);
    }
    const payload = await response.json();
    if (!payload.success) {
        throw new Error(payload.error || 'Unable to load trends');
    }
    return payload.data;
}

function getColor(value, max) {
    if (max === 0) return '#2D3250';
    const ratio = value / max;
    const start = [64, 209, 183];
    const end = [255, 83, 112];
    const blend = start.map((base, idx) =>
        Math.round(base + (end[idx] - base) * ratio)
    );
    return `rgb(${blend.join(',')})`;
}

function initTrendSurface(months, categories, surface) {
    const canvas = document.getElementById('trendSurface');
    if (!canvas) return;

    const chart = echarts.init(canvas);
    const maxValue = surface.reduce((max, item) => Math.max(max, item.value), 0);

    const seriesData = surface
        .filter((item) => item.value > 0)
        .map((item) => [
            months.indexOf(item.month),
            categories.indexOf(item.category),
            item.value,
        ]);

    chart.setOption({
        tooltip: {
            formatter: (info) => {
                const month = months[info.value[0]];
                const category = categories[info.value[1]];
                const value = info.value[2];
                return `${month}<br/><strong>${category}</strong><br/>Mentions: ${value}`;
            },
        },
        visualMap: {
            show: false,
            min: 0,
            max: maxValue || 1,
        },
        xAxis3D: {
            type: 'category',
            data: months,
            axisLabel: { color: '#ADB5BD' },
        },
        yAxis3D: {
            type: 'category',
            data: categories,
            axisLabel: { color: '#ADB5BD' },
        },
        zAxis3D: {
            type: 'value',
            axisLabel: { color: '#ADB5BD' },
        },
        grid3D: {
            boxWidth: 140,
            boxDepth: 90,
            light: {
                main: {
                    intensity: 1.2,
                    shadow: true,
                },
                ambient: {
                    intensity: 0.3,
                },
            },
            viewControl: {
                projection: 'perspective',
                autoRotate: true,
                autoRotateAfterStill: 10,
            },
        },
        series: [
            {
                type: 'bar3D',
                data: seriesData,
                shading: 'lambert',
                itemStyle: {
                    color: (info) => getColor(info.value[2], maxValue),
                },
                label: {
                    show: false,
                    formatter: (info) => info.value[2],
                },
            },
        ],
    });

    window.addEventListener('resize', () => chart.resize());
}

function renderHashtags(list) {
    const container = document.getElementById('trendHashtags');
    if (!container) return;
    container.innerHTML = '';
    list.forEach(([tag, count]) => {
        const li = document.createElement('li');
        li.innerHTML = `<span>#${tag}</span><strong>${count}</strong>`;
        container.appendChild(li);
    });
}

document.addEventListener('DOMContentLoaded', async () => {
    try {
        const payload = await loadTrendData();
        initTrendSurface(payload.months, payload.categories, payload.surface);
        renderHashtags(payload.top_topics);
    } catch (error) {
        console.error('Trend load error', error);
        const message = document.createElement('p');
        message.className = 'error-message';
        message.textContent = `Unable to load trend analytics. ${error.message}`;
        document.querySelector('.analytics-content')?.prepend(message);
    }
});

