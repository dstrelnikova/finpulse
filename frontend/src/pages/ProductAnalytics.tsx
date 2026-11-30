import { useEffect, useState } from "react";
import { AnalyticsOverview, calculateSampleSize, getAnalyticsOverview, SampleSizeResult } from "../api/analytics";

function metric(value: number | null, suffix = "") {
  return value === null ? "Недостаточно данных" : `${value}${suffix}`;
}

export default function ProductAnalytics() {
  const [days, setDays] = useState(7);
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [error, setError] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true); setError(false); setData(null);
    void getAnalyticsOverview(days).then((result) => active && setData(result)).catch(() => active && setError(true)).finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [days]);

  return <section className="space-y-5">
    <div className="flex flex-col gap-3 rounded-lg border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-end sm:justify-between">
      <div><p className="text-xs font-semibold uppercase tracking-wide text-blue-600">Admin only</p><h1 className="mt-1 text-2xl font-bold">Продуктовая аналитика</h1><p className="mt-1 text-sm text-slate-600">Реальные агрегированные события; не содержит текстов чата или персональных данных.</p></div>
      <label className="text-sm font-medium text-slate-700">Период <select aria-label="Период аналитики" className="ml-2 rounded border border-slate-300 bg-white px-2 py-1" value={days} onChange={(e) => setDays(Number(e.target.value))}><option value={7}>7 дней</option><option value={28}>28 дней</option><option value={90}>90 дней</option></select></label>
    </div>
    {loading && <div className="rounded-lg border border-slate-200 bg-white p-5 text-sm text-slate-500">Загружаю агрегированные метрики…</div>}
    {error && <div className="rounded-lg border border-red-200 bg-red-50 p-5 text-sm text-red-800">Не удалось загрузить аналитику. Попробуйте обновить страницу.</div>}
    {data && !loading && <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[["Активные пользователи", data.active_users], ["Сессии", data.sessions], ["Новые регистрации", data.new_registrations], ["Активированы", data.activated_users]].map(([label, value]) => <div key={String(label)} className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm"><p className="text-sm text-slate-500">{label}</p><p className="mt-2 text-2xl font-bold">{value}</p></div>)}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"><h2 className="font-semibold">Конверсионная воронка</h2><ol className="mt-4 space-y-3">{data.funnel.map((step) => <li key={step.step} className="flex items-center justify-between border-b border-slate-100 pb-3 text-sm"><span>{step.step}</span><span className="font-semibold">{step.users} <span className="font-normal text-slate-500">{step.conversion_from_previous === null ? "" : `(${Math.round(step.conversion_from_previous * 100)}%)`}</span></span></li>)}</ol></section>
        <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"><h2 className="font-semibold">AI и активация</h2><dl className="mt-4 space-y-3 text-sm"><div className="flex justify-between"><dt>Просмотры AI-анализа</dt><dd className="font-semibold">{data.ai_analysis_views}</dd></div><div className="flex justify-between"><dt>Активация</dt><dd className="font-semibold">{metric(data.activation_rate === null ? null : Math.round(data.activation_rate * 100), "%")}</dd></div><div className="flex justify-between"><dt>Успешные ответы чата</dt><dd className="font-semibold">{metric(data.ai_success_rate === null ? null : Math.round(data.ai_success_rate * 100), "%")}</dd></div></dl><p className="mt-6 rounded bg-slate-50 p-3 text-xs leading-relaxed text-slate-600">{data.note}</p></section>
      </div>
      <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"><h2 className="font-semibold">Research mode · FINPULSE-EXP-002</h2><p className="mt-1 text-sm text-slate-600">Пилотные результаты: не интерпретируйте их как вывод до заданного размера выборки и проверки guardrail-метрик.</p><div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><Metric label="Стартовало" value={data.research_started} /><Metric label="Завершило" value={data.research_completed} /><Metric label="Оценок AI" value={data.feedback_responses} /><Metric label="Ошибок AI" value={data.factual_error_reports} /></div><div className="mt-5 overflow-x-auto"><table className="w-full min-w-[520px] text-left text-sm"><thead className="border-b text-slate-500"><tr><th className="pb-2">Вариант</th><th className="pb-2">Старт</th><th className="pb-2">Завершили</th><th className="pb-2">Медиана времени</th><th className="pb-2">Точность</th></tr></thead><tbody>{data.experiment_variants.map((row) => <tr key={row.variant} className="border-b border-slate-100"><td className="py-3 font-semibold">{row.variant === "control" ? "A · учебный материал" : "B · готовое объяснение"}</td><td>{row.started}</td><td>{row.completed}</td><td>{row.median_seconds === null ? "—" : `${row.median_seconds} сек.`}</td><td>{row.accuracy === null ? "—" : `${Math.round(row.accuracy * 100)}%`}</td></tr>)}</tbody></table></div></section>
      <SampleSizeCalculator />
    </>}
  </section>;
}

function Metric({ label, value }: { label: string; value: number }) { return <div className="rounded border border-slate-100 bg-slate-50 p-3"><p className="text-xs text-slate-500">{label}</p><p className="mt-1 text-lg font-semibold">{value}</p></div>; }

function SampleSizeCalculator() {
  const [baseline, setBaseline] = useState("70");
  const [stdDev, setStdDev] = useState("25");
  const [mde, setMde] = useState("10");
  const [traffic, setTraffic] = useState("20");
  const [result, setResult] = useState<SampleSizeResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit() {
    setLoading(true); setError(null);
    try {
      const data = await calculateSampleSize({
        metric_type: "continuous", alpha: 0.05, power: 0.8, allocation_ratio: 1,
        std_dev: Number(stdDev), absolute_mde: Number(mde), daily_traffic: Number(traffic),
      });
      setResult(data);
    } catch { setError("Проверьте параметры: они должны быть больше нуля."); }
    finally { setLoading(false); }
  }

  return <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
    <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">Experiment planning</p>
    <h2 className="mt-1 font-semibold">Калькулятор размера выборки</h2>
    <p className="mt-1 text-sm text-slate-600">Планирование fixed-horizon теста для времени выполнения задания. Это расчёт до запуска, а не результат эксперимента.</p>
    <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <NumberField label="Baseline, сек." value={baseline} onChange={setBaseline} />
      <NumberField label="Ст. отклонение" value={stdDev} onChange={setStdDev} />
      <NumberField label="Полезный MDE, сек." value={mde} onChange={setMde} />
      <NumberField label="Участников/день" value={traffic} onChange={setTraffic} />
    </div>
    <button onClick={() => void submit()} disabled={loading} className="mt-4 rounded-md bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{loading ? "Считаю..." : "Рассчитать"}</button>
    {error && <p className="mt-3 text-sm text-red-700">{error}</p>}
    {result && <div className="mt-4 grid gap-3 rounded-md bg-slate-50 p-4 sm:grid-cols-3"><Metric label="Всего участников" value={result.total} /><Metric label="На вариант" value={result.control} /><div><p className="text-xs text-slate-500">Оценочная длительность</p><p className="mt-1 text-lg font-semibold">{result.estimated_days ? `${result.estimated_days} дн.` : "—"}</p></div><p className="sm:col-span-3 text-xs leading-relaxed text-slate-500">Baseline {baseline} сек. - контекст для практической значимости; размер выборки определяется разбросом и полезным MDE. {result.warning}</p></div>}
  </section>;
}

function NumberField({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return <label className="text-sm font-medium text-slate-700">{label}<input type="number" min="0" step="any" value={value} onChange={(event) => onChange(event.target.value)} className="mt-1 h-10 w-full rounded border border-slate-300 px-3 font-normal" /></label>;
}
