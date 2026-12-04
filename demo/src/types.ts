export type PerLabel = { label: string; support: number; recall: string; precision: string; f1: string };
export type Side = { macroF1: string; perLabel: PerLabel[]; statusCounts: Record<string, number> };
export type Interval = { point: number; ci95: [number, number] };
export type Crossover = { review: string; outcome: string; equality: number | null; firstStrictSaving: number | null };
export type ModelResult = {
  id: string;
  name: string;
  revision: string;
  provider: string;
  run: string;
  quality: { specialist: Side; general: Side; gate: { passed: boolean; specialist_macro_f1: string; min_recall?: string } & Record<string, unknown> };
  general: { label: string | null; status: string }[];
  cost: {
    evaluatedItems: number;
    baselineInference: string;
    specialistInference: string;
    baselineFixed: string;
    specialistFixed: string;
    specialistComponents: Record<string, string>;
    baselineMissed: number;
    specialistMissed: number;
    defaultReview: string;
    forecastVolume: number;
    horizon: string;
    pythonCrossovers: Crossover[];
  };
  measured: { generalMedianMs: number; generalMeanMs: number; generalTotalMs: number; note: string };
  evidence: {
    comparison: {
      resamples: number;
      items: number;
      specialist_macro_f1: Interval;
      general_macro_f1: Interval;
      macro_f1_difference: Interval;
      mcnemar_exact: { only_specialist_correct: number; only_general_correct: number; p_value_two_sided: number };
      assumptions: string[];
    };
    calibration: {
      expected_calibration_error: number;
      brier_score: number;
      correctness_roc_auc: number | null;
      correctness_average_precision: number | null;
      bins: { range: [number, number]; count: number; mean_confidence: number; accuracy: number }[];
    };
    replay: { paths: number; requests_per_path: number; probability_net_positive_at_end: number; net_position_p05: number; max_drawdown_p95: number };
    drift: { psi: number; reading: string };
  };
  timings: { specialist_train_wall_time_ms: number; specialist_evaluation_wall_time_ms: number; analysis_host: string };
};
export type Item = { id: string; text: string; gold: string; specialist: string | null; confidence: number | null };
export type Results = {
  task: string;
  labels: string[];
  splits: Record<string, number>;
  trainRowsDroppedForOverlap: number;
  sources: Record<string, { url: string; sha256: string }>;
  items: Item[];
  models: ModelResult[];
};
