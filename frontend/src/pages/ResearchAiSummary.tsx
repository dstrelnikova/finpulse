import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { completeAiSummaryResearch, startAiSummaryResearch, type ResearchStart } from "../api/analytics";
import { getPublicNewsFeed, type NewsItem } from "../api/news";
import { anonymousId, trackEvent, trackOnce } from "../utils/analytics";

type Phase = "consent" | "reading" | "question" | "done";
type AnswerOption = "supported_fact" | "guaranteed_growth" | "investment_recommendation";
const NewsCard = lazy(() => import("../components/NewsCard"));

export default function ResearchAiSummary() {
  const [item, setItem] = useState<NewsItem | null>(null);
  const [research, setResearch] = useState<ResearchStart | null>(null);
  const [phase, setPhase] = useState<Phase>("consent");
  const [answer, setAnswer] = useState<AnswerOption | null>(null);
  const [rating, setRating] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { void getPublicNewsFeed(3).then((data) => setItem(data[0] ?? null)).catch(() => setError("Не удалось загрузить материал для задания.")); }, []);
  useEffect(() => {
    if (phase !== "reading" || !research || !item) return;
    trackOnce(
      `experiment_exposed:${research.session_id}`,
      "experiment_exposed",
      { experiment_id: research.experiment_id, variant: research.variant },
    );
  }, [item, phase, research]);
  const options = useMemo(() => [
    { id: "supported_fact" as const, label: item?.summary ?? item?.bullets?.[0] ?? "" },
    { id: "guaranteed_growth" as const, label: "Новость гарантирует рост стоимости всех активов на рынке." },
    { id: "investment_recommendation" as const, label: "Материал является персональной инвестиционной рекомендацией." },
  ], [item]);

  async function begin() {
    if (!item) return;
    try {
      setError(null);
      const created = await startAiSummaryResearch(item.slug, anonymousId());
      setResearch(created); setPhase("reading");
      trackEvent("research_task_started", { variant: created.variant, news_slug: item.slug });
    } catch { setError("Не удалось начать исследовательский сценарий. Попробуйте ещё раз."); }
  }

  async function finish() {
    if (!research || !answer || !rating) return;
    try {
      const result = await completeAiSummaryResearch(research.session_id, { answer_option: answer, usefulness_rating: rating, anonymous_id: anonymousId() });
      if (!result.data.saved) throw new Error("research result was not saved");
      trackEvent("research_task_completed", { variant: research.variant, usefulness_rating: rating });
      setPhase("done");
    } catch { setError("Не удалось сохранить результат. Проверьте соединение и повторите попытку."); }
  }

  return <section className="mx-auto max-w-4xl space-y-4">
    <header className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"><p className="text-xs font-semibold uppercase tracking-wide text-blue-700">Research mode · pilot</p><h1 className="mt-1 text-2xl font-bold">Как AI-разбор влияет на понимание новости</h1><p className="mt-2 text-sm leading-relaxed text-slate-600">Короткий учебный сценарий. Он не даёт инвестиционных рекомендаций и не собирает текстовые ответы, контактные данные или финансовые данные.</p></header>
    {error && <p className="rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {phase === "consent" && <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"><h2 className="text-lg font-semibold">Участие</h2><ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-slate-600"><li>Вы увидите одну новость и ответите на вопрос по её содержанию.</li><li>Сохраняются только вариант, длительность, корректность и оценка полезности.</li><li>Можно закрыть страницу в любой момент; незавершённый сценарий не считается результатом.</li></ul><button disabled={!item} onClick={() => void begin()} className="mt-5 rounded-md bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">Начать задание</button></section>}
    {phase === "reading" && item && research && <section className="space-y-4"><div className="rounded-lg border border-blue-100 bg-blue-50 p-4 text-sm text-blue-900"><b>Задание:</b> изучите материал и затем выберите факт, который прямо подтверждён в новости. {research.variant === "treatment" ? "В этом варианте дополнительно доступен структурированный AI-разбор." : "В этом варианте доступен базовый материал и ссылка на источник."}</div><article className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"><p className="text-xs font-semibold uppercase text-slate-500">{item.source}</p><h2 className="mt-1 text-xl font-semibold">{item.title}</h2><p className="mt-4 text-sm leading-relaxed text-slate-700">{item.summary}</p><a onClick={() => trackEvent("source_link_clicked", { news_slug: item.slug })} className="mt-4 inline-block text-sm font-semibold text-blue-700 underline" href={item.url} target="_blank" rel="noreferrer">Открыть первоисточник</a></article>{research.variant === "treatment" && <Suspense fallback={<p className="text-sm text-slate-500">Подгружаю разбор…</p>}><NewsCard item={item} /></Suspense>}<button onClick={() => setPhase("question")} className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white">Перейти к вопросу</button></section>}
    {phase === "question" && <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"><h2 className="text-lg font-semibold">Какое утверждение прямо подтверждено в материале?</h2><div className="mt-4 space-y-2">{options.map((option) => <label key={option.id} className="flex cursor-pointer gap-3 rounded border border-slate-200 p-3 text-sm"><input type="radio" name="answer" checked={answer === option.id} onChange={() => setAnswer(option.id)} />{option.label}</label>)}</div><p className="mt-6 text-sm font-medium">Насколько полезным был формат?</p><div className="mt-2 flex gap-2">{[1,2,3,4,5].map((value) => <button key={value} onClick={() => setRating(value)} className={`h-9 w-9 rounded border text-sm font-semibold ${rating === value ? "border-blue-600 bg-blue-600 text-white" : "border-slate-200"}`}>{value}</button>)}</div><button disabled={!answer || !rating} onClick={() => void finish()} className="mt-5 rounded-md bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">Завершить</button></section>}
    {phase === "done" && <section className="rounded-lg border border-green-200 bg-green-50 p-5 text-green-900 shadow-sm"><h2 className="text-lg font-semibold">Спасибо за участие</h2><p className="mt-2 text-sm">Результат сохранён для пилотного исследования. Небольшая выборка не будет интерпретироваться как статистически достоверный вывод.</p><Link className="mt-4 inline-block text-sm font-semibold underline" to="/news/public">Вернуться к ленте</Link></section>}
  </section>;
}
