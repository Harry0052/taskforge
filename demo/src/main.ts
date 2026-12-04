import './style.css';
import {
  CategoryScale,
  Chart,
  Legend,
  LineController,
  LineElement,
  LinearScale,
  PointElement,
  Tooltip,
} from 'chart.js';
import { solve, toUnits, totalUsd, unitsToNumber, type Outcome, type Party } from './breakeven';
import type { Item, ModelResult, Results } from './types';
import { cssVar, fetchJson, fmtInt, fmtNum, h, mountShell, seriesColors } from './ui';

Chart.register(CategoryScale, LinearScale, LineController, LineElement, PointElement, Legend, Tooltip);

const REPO = 'Harry0052/taskforge';
const usd = (value: number): string =>
  value === 0 ? "$0.00" :
  value >= 1000
    ? `$${fmtInt(value)}`
    : value >= 0.01
      ? `$${fmtNum(value, 2)}`
      : `$${value.toFixed(7).replace(/0+$/, '')}`;
const pct = (text: string): string => fmtNum(Number(text) * 100, 1) + '%';
const label = (text: string | null): string => (text === null ? '— no label' : text.replaceAll('_', ' '));

const app = mountShell({
  title: 'TaskForge',
  pitch:
    'Where does a small specialist classifier beat a general LLM on quality and total cost? Real Banking77 text, real recorded model outputs, exact break-even arithmetic.',
  repo: REPO,
  datasets: [
    { name: 'Banking77 (PolyAI)', license: 'CC BY 4.0', url: 'https://github.com/PolyAI-LDN/task-specific-datasets' },
    { name: 'HELM finance v1.0.0 recorded outputs (Stanford CRFM)', license: 'Apache-2.0 (HELM project)', url: 'https://crfm.stanford.edu/helm/' },
    { name: 'LiteLLM price table', license: 'MIT', url: 'https://github.com/BerriAI/litellm' },
  ],
  notice:
    'Research software, not advice. Quality figures are measured on 71 held-out requests. Dollar figures depend on analyst-supplied assumptions you can change above.',
});

async function start(): Promise<void> {
  let data: Results;
  try {
    data = await fetchJson<Results>('./data/results.json');
  } catch (error) {
    app.append(h('p', { class: 'callout', role: 'alert' }, `Could not load the evaluation data: ${String(error)}`));
    return;
  }
  render(data);
}

function render(data: Results): void {
  let model = data.models[0] as ModelResult;
  const state = { review: Number(model.cost.defaultReview), build: Number(model.cost.specialistFixed), logVolume: Math.log10(model.cost.forecastVolume) };

  // ---------- controls ----------
  const modelSelect = h('select', { id: 'model', 'data-testid': 'model' },
    ...data.models.map((m) => h('option', { value: m.id }, `${m.name} ${m.revision}`)));
  const reviewInput = h('input', { id: 'review', type: 'range', min: 0, max: 5, step: 0.05, value: state.review });
  const reviewOut = h('output', { for: 'review', 'data-testid': 'review-out' });
  const buildInput = h('input', { id: 'build', type: 'range', min: 0, max: 5000, step: 50, value: state.build });
  const buildOut = h('output', { for: 'build', 'data-testid': 'build-out' });
  const volumeInput = h('input', { id: 'volume', type: 'range', min: 2, max: 6.5, step: 0.05, value: state.logVolume });
  const volumeOut = h('output', { for: 'volume', 'data-testid': 'volume-out' });
  const reset = h('button', { type: 'button', id: 'reset' }, 'Reset to recorded profile');

  const stats = h('div', { class: 'stats', 'aria-live': 'polite' });
  const chartCanvas = h('canvas', { role: 'img', 'aria-label': 'Total cost of the general model and the specialist against request volume' });
  const costTable = h('tbody');
  const qualityBody = h('div');
  const itemsBody = h('tbody');
  const filter = h('select', { id: 'filter' },
    h('option', { value: 'all' }, 'All 71 requests'),
    h('option', { value: 'spec-wrong' }, 'Specialist wrong'),
    h('option', { value: 'gen-wrong' }, 'General model wrong or no valid label'),
    h('option', { value: 'disagree' }, 'Where they disagree'));
  const itemCount = h('span', { class: 'muted', 'data-testid': 'item-count' });

  app.append(
    h('section', { class: 'card' },
      h('h2', {}, 'Break-even calculator'),
      h('p', { class: 'sub' }, 'Quality is frozen from the real evaluation below. These controls change only the dollar assumptions.'),
      h('div', { class: 'controls' },
        h('label', {}, 'General model (recorded run)', modelSelect),
        h('label', {}, 'Review price per unrouted request ', reviewOut, reviewInput),
        h('label', {}, 'Specialist build cost ', buildOut, buildInput),
        h('label', {}, 'Request volume in the horizon ', volumeOut, volumeInput),
        reset)),
    h('section', { class: 'card' },
      h('h2', {}, 'Result'),
      h('p', { class: 'sub', id: 'horizon' }),
      stats,
      h('div', { class: 'chart', style: 'margin-top:16px' }, chartCanvas),
      h('ul', { class: 'legend', id: 'legend' }),
      h('div', { class: 'table-scroll' },
        h('table', { class: 'data', 'data-testid': 'cost-table' },
          h('caption', { class: 'muted' }, 'The same numbers as the chart'),
          h('thead', {}, h('tr', {}, h('th', {}, 'Requests'), h('th', { class: 'num' }, 'General model total'), h('th', { class: 'num' }, 'Specialist total'), h('th', { class: 'num' }, 'Specialist saving'))),
          costTable)),
      h('p', { class: 'callout simulated' },
        'Dollar totals are modelled from analyst-supplied assumptions (review price, build cost, CPU cost) and recorded token prices. They are not measurements, and they apply only to this horizon and these assumptions.')),
    qualityBody,
    h('section', { class: 'card' },
      h('h2', {}, 'Drill down: every evaluation request'),
      h('p', { class: 'sub' }, 'Real Banking77 test text. The general model was prompted with all 77 intents; an answer outside the four routing labels cannot route the request and is counted as no label, never dropped.'),
      h('div', { class: 'controls' }, h('label', {}, 'Show', filter), itemCount),
      h('div', { class: 'table-scroll' },
        h('table', { class: 'data', 'data-testid': 'items' },
          h('thead', {}, h('tr', {}, h('th', {}, 'Request text'), h('th', {}, 'Gold label'), h('th', {}, 'Specialist'), h('th', {}, 'General model'))),
          itemsBody))),
    h('section', { class: 'card' },
      h('h2', {}, 'What this does not show'),
      h('ul', {},
        h('li', {}, 'Banking77 labels are noisy: many get_physical_card requests are about PINs. The specialist learns that dataset convention and the general model does not, so part of its edge is label convention, not better language understanding.'),
        h('li', {}, 'Only abstentions, timeouts and no-results are charged a review. A request that is scored but misrouted carries no cost in this model.'),
        h('li', {}, `The general model rows are single recorded runs at temperature 0 with a 77-way prompt. No model was called to build this page. ${data.splits.evaluation} evaluation requests, ${data.splits.train} train, ${data.splits.validation} validation.`)))
  );

  // ---------- derived state ----------
  const parties = (m: ModelResult): { general: Party; specialist: Party; evaluated: bigint } => ({
    general: { fixed: toUnits(m.cost.baselineFixed), inference: toUnits(m.cost.baselineInference), missed: BigInt(m.cost.baselineMissed) },
    specialist: { fixed: toUnits(String(state.build.toFixed(2))), inference: toUnits(m.cost.specialistInference), missed: BigInt(m.cost.specialistMissed) },
    evaluated: BigInt(m.cost.evaluatedItems),
  });
  const reviewUnits = (): bigint => toUnits(state.review.toFixed(2));
  const volume = (): number => Math.round(10 ** state.logVolume);

  let chart: Chart | null = null;
  const describe = (o: Outcome): { value: string; note: string } => {
    switch (o.kind) {
      case 'finite':
        return { value: fmtInt(Number(o.firstStrictSaving)), note: o.equality === null ? 'first request with a strict saving' : `totals tie at request ${fmtInt(Number(o.equality))}; strict saving starts one request later` };
      case 'already_cheaper':
        return { value: '1', note: 'specialist is cheaper from the first request' };
      case 'never':
        return { value: 'never', note: 'no favorable large-volume break-even' };
      default:
        return { value: 'never', note: 'cheaper only at low volume: no favorable large-volume break-even' };
    }
  };

  function update(): void {
    const { general, specialist, evaluated } = parties(model);
    const review = reviewUnits();
    const outcome = solve(general, specialist, review, evaluated);
    const n = volume();
    const g = totalUsd(general, review, evaluated, n);
    const s = totalUsd(specialist, review, evaluated, n);
    reviewOut.textContent = `$${fmtNum(state.review, 2)}`;
    buildOut.textContent = `$${fmtInt(state.build)}`;
    volumeOut.textContent = `${fmtInt(n)} requests`;
    const first = describe(outcome);
    const gate = model.quality.gate;
    const horizon = app.querySelector('#horizon');
    if (horizon) horizon.textContent = `Horizon: ${model.cost.horizon}. Specialist vs ${model.name} ${model.revision} on ${model.cost.evaluatedItems} held-out requests.`;
    stats.replaceChildren(
      stat('Break-even request', first.value, first.note, 'breakeven'),
      stat(`General model at ${fmtInt(n)}`, usd(g), `${usd(unitsToNumber(general.inference) + (Number(general.missed) / model.cost.evaluatedItems) * state.review)} per request`, 'total-general'),
      stat(`Specialist at ${fmtInt(n)}`, usd(s), `${usd(unitsToNumber(specialist.inference) + (Number(specialist.missed) / model.cost.evaluatedItems) * state.review)} per request`, 'total-specialist'),
      stat('Saving at this volume', g - s >= 0 ? usd(g - s) : `-${usd(s - g)}`, g > s ? 'specialist cheaper' : 'general model cheaper or equal', 'saving'),
      stat('Quality gate', gate.passed ? '✓ passed' : '✕ failed', `specialist macro-F1 ${model.quality.specialist.macroF1}, frozen`, 'gate'),
    );
    // cost table
    const points = [0, ...(outcome.kind === 'finite' ? [Number(outcome.firstStrictSaving)] : []), Math.round(n / 2), n].sort((a, b) => a - b);
    costTable.replaceChildren(...[...new Set(points)].map((r) => {
      const a = totalUsd(general, review, evaluated, r);
      const b = totalUsd(specialist, review, evaluated, r);
      return h('tr', {}, h('td', {}, fmtInt(r)), h('td', { class: 'num' }, usd(a)), h('td', { class: 'num' }, usd(b)), h('td', { class: 'num' }, a >= b ? usd(a - b) : `-${usd(b - a)}`));
    }));
    paintChart(general, specialist, evaluated, review, n, outcome);
  }

  function stat(labelText: string, value: string, note: string, id: string): HTMLElement {
    return h('div', { class: 'stat' }, h('div', { class: 'label' }, labelText), h('div', { class: 'value', 'data-testid': id }, value), h('div', { class: 'note' }, note));
  }

  function paintChart(general: Party, specialist: Party, evaluated: bigint, review: bigint, n: number, outcome: Outcome): void {
    const upper = Math.max(n, outcome.kind === 'finite' ? Number(outcome.firstStrictSaving) * 2 : 0);
    const steps = 40;
    const xs = Array.from({ length: steps + 1 }, (_, i) => Math.round((upper * i) / steps));
    const colors = seriesColors();
    const axis = cssVar('--axis');
    const grid = cssVar('--grid');
    const text = cssVar('--text-2');
    const datasets = [
      { label: `${model.name} (recorded outputs)`, data: xs.map((x) => totalUsd(general, review, evaluated, x)), borderColor: colors[0], backgroundColor: colors[0], borderWidth: 2, pointRadius: 0, pointHoverRadius: 4 },
      { label: 'Specialist (TF-IDF + logistic regression)', data: xs.map((x) => totalUsd(specialist, review, evaluated, x)), borderColor: colors[1], backgroundColor: colors[1], borderWidth: 2, pointRadius: 0, pointHoverRadius: 4 },
    ];
    chart?.destroy();
    chart = new Chart(chartCanvas, {
      type: 'line',
      data: { labels: xs.map(fmtInt), datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${usd(Number(c.parsed.y))}` } },
        },
        scales: {
          x: { grid: { color: grid }, border: { color: axis }, ticks: { color: text, maxTicksLimit: 6 }, title: { display: true, text: 'Requests', color: text } },
          y: { grid: { color: grid }, border: { color: axis }, ticks: { color: text, callback: (v) => usd(Number(v)) }, title: { display: true, text: 'Total cost (USD)', color: text } },
        },
      },
    });
    document.querySelector('#legend')?.replaceChildren(
      ...datasets.map((d) => h('li', {}, h('span', { class: 'swatch', style: `background:${d.borderColor}` }), d.label)),
    );
  }

  function renderQuality(): void {
    const q = model.quality;
    const ev = model.evidence;
    const c = ev.comparison;
    const rows = q.specialist.perLabel.map((row, i) => {
      const g = q.general.perLabel[i] as (typeof row);
      return h('tr', {}, h('td', {}, label(row.label)), h('td', { class: 'num' }, String(row.support)), h('td', { class: 'num' }, pct(row.recall)), h('td', { class: 'num' }, pct(g.recall)));
    });
    const ci = (v: { point: number; ci95: [number, number] }): string => `${fmtNum(v.point, 3)} (95% CI ${fmtNum(v.ci95[0], 3)} to ${fmtNum(v.ci95[1], 3)})`;
    qualityBody.replaceChildren(
      h('section', { class: 'card' },
        h('h2', {}, 'Quality on the locked evaluation set'),
        h('p', { class: 'sub' }, 'Frozen before any cost arithmetic. Unrouted requests stay in the denominator; support counts the gold labels.'),
        h('div', { class: 'stats' },
          stat('Specialist macro-F1', ci(c.specialist_macro_f1), 'bootstrap, paired resampling', 'f1-specialist'),
          stat(`${model.name} macro-F1`, ci(c.general_macro_f1), `${q.general.statusCounts.abstain ?? 0} requests got no valid label`, 'f1-general'),
          stat('Difference', ci(c.macro_f1_difference), `exact McNemar p = ${c.mcnemar_exact.p_value_two_sided.toPrecision(2)}; ${c.mcnemar_exact.only_specialist_correct} vs ${c.mcnemar_exact.only_general_correct} discordant`, 'f1-diff')),
        h('div', { class: 'table-scroll', style: 'margin-top:14px' },
          h('table', { class: 'data', 'data-testid': 'recall' },
            h('thead', {}, h('tr', {}, h('th', {}, 'Label'), h('th', { class: 'num' }, 'Support'), h('th', { class: 'num' }, 'Specialist recall'), h('th', { class: 'num' }, 'General recall'))),
            h('tbody', {}, ...rows))),
        h('p', { class: 'muted' }, `Calibration of the specialist's top-class probability: ECE ${fmtNum(ev.calibration.expected_calibration_error, 3)}, Brier ${fmtNum(ev.calibration.brier_score, 3)}, correctness ROC AUC ${fmtNum(ev.calibration.correctness_roc_auc ?? 0, 3)}. It is under-confident, so do not read its probabilities as likelihoods without recalibrating.`),
        h('p', { class: 'muted' }, `Counterfactual replay (${fmtInt(ev.replay.paths)} seeded paths of ${fmtInt(ev.replay.requests_per_path)} recorded-outcome requests, a bootstrap and not a time series): net position positive in ${fmtNum(ev.replay.probability_net_positive_at_end * 100, 1)}% of paths at the default assumptions; 5th percentile ${usd(ev.replay.net_position_p05)}. Drift PSI between validation labels and evaluation predictions: ${fmtNum(ev.drift.psi, 3)} (${ev.drift.reading}).`)),
      h('section', { class: 'card' },
        h('h2', {}, 'Measured timings (not prices)'),
        h('p', { class: 'sub' }, 'Wall times are reported on their own and never converted into the dollars above.'),
        h('div', { class: 'stats' },
          stat(`${model.name}, median per request`, `${fmtInt(model.measured.generalMedianMs)} ms`, 'hosted API call recorded by HELM; network included', 'lat-general'),
          stat('Specialist training', `${fmtNum(model.timings.specialist_train_wall_time_ms, 0)} ms`, `one CPU thread, ${model.timings.analysis_host}, at demo build`, 'train-ms'),
          stat('Specialist scoring, 71 requests', `${fmtNum(model.timings.specialist_evaluation_wall_time_ms, 1)} ms`, 'same host, at demo build', 'score-ms'))),
    );
  }

  function renderItems(): void {
    const mode = (filter as HTMLSelectElement).value;
    const rows: HTMLElement[] = [];
    data.items.forEach((item: Item, i: number) => {
      const g = model.general[i] ?? { label: null, status: 'no_result' };
      const specWrong = item.specialist !== item.gold;
      const genWrong = g.label !== item.gold;
      const keep =
        mode === 'all' || (mode === 'spec-wrong' && specWrong) || (mode === 'gen-wrong' && genWrong) || (mode === 'disagree' && item.specialist !== g.label);
      if (!keep) return;
      rows.push(h('tr', {}, h('td', {}, item.text), h('td', {}, label(item.gold)),
        h('td', {}, specWrong ? '✕ ' : '✓ ', label(item.specialist)),
        h('td', {}, genWrong ? '✕ ' : '✓ ', label(g.label))));
    });
    itemsBody.replaceChildren(...rows);
    itemCount.textContent = `${rows.length} of ${data.items.length} requests shown`;
  }

  // ---------- events ----------
  const sync = (): void => {
    state.review = Number((reviewInput as HTMLInputElement).value);
    state.build = Number((buildInput as HTMLInputElement).value);
    state.logVolume = Number((volumeInput as HTMLInputElement).value);
    update();
  };
  for (const input of [reviewInput, buildInput, volumeInput]) input.addEventListener('input', sync);
  modelSelect.addEventListener('change', () => {
    model = data.models.find((m) => m.id === (modelSelect as HTMLSelectElement).value) ?? model;
    renderQuality();
    renderItems();
    update();
  });
  filter.addEventListener('change', renderItems);
  reset.addEventListener('click', () => {
    (reviewInput as HTMLInputElement).value = model.cost.defaultReview;
    (buildInput as HTMLInputElement).value = String(Number(model.cost.specialistFixed));
    (volumeInput as HTMLInputElement).value = String(Math.log10(model.cost.forecastVolume));
    sync();
  });
  window.addEventListener('themechange', update);
  renderQuality();
  renderItems();
  update();
}

void start();
