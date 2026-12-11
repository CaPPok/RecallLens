(() => {
  const rows = JSON.parse(document.getElementById('research-matching').textContent);
  const palette = getComputedStyle(document.documentElement);
  const colors = ['--rl-accent', '--rl-ink', '--rl-muted', '--rl-sand', '--rl-accent-ink', '--rl-text-muted'];
  const plots = [
    [['coverage', 'Coverage'], ['recall_all_positive', 'Recall toàn bộ dương'],
      ['false_alert_rate_all_negative', 'Cảnh báo trên toàn bộ âm']],
    [['tp', 'TP'], ['tn', 'TN'], ['fp', 'FP'], ['fn', 'FN'],
      ['abstained_positive', 'AP'], ['abstained_negative', 'AN']],
  ];
  document.querySelectorAll('.research-plot canvas').forEach((canvas, index) => {
    const stacked = index === 1;
    new Chart(canvas, {
      type: 'bar',
      data: {
        labels: rows.map(row => row.method),
        datasets: plots[index].map(([key, label], i) => ({
          label, backgroundColor: palette.getPropertyValue(colors[i]).trim(),
          data: rows.map(row => row[key] === '' || row[key] == null ? null : Number(row[key])),
        })),
      },
      options: {
        animation: false, responsive: true, maintainAspectRatio: false,
        scales: {x: {stacked}, y: {stacked, beginAtZero: true, max: stacked ? undefined : 1}},
        plugins: {legend: {position: 'bottom'}},
      },
    });
  });
})();
