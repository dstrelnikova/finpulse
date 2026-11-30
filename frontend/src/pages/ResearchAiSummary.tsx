import { useEffect, useRef, useState } from "react";
import {
  completeAiSummaryResearch,
  grantAiSummaryResearchConsent,
  startAiSummaryResearch,
  withdrawAiSummaryResearch,
  type ResearchStart,
} from "../api/analytics";
import {
  clearResearchDeletionToken,
  researchParticipantIdIsPersisted,
  researchDeletionToken,
  researchParticipantId,
  storeResearchDeletionToken,
  trackEvent,
  trackOnce,
} from "../utils/analytics";

export default function ResearchAiSummary() {
  const [research, setResearch] = useState<ResearchStart | null>(null);
  const [phase, setPhase] = useState("consent");
  const [consentActive, setConsentActive] = useState(() => Boolean(researchDeletionToken()));
  const [consentGrantedAt, setConsentGrantedAt] = useState<string | null>(null);
  const [answer, setAnswer] = useState("");
  const [rating, setRating] = useState(0);
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (phase !== "reading" || !research) return;
    const frame = requestAnimationFrame(() => {
      void trackOnce(`experiment_exposed:${research.session_id}`, "experiment_exposed",
        { experiment_id: research.experiment_id, variant: research.variant },
        { anonymousId: researchParticipantId(), sessionId: research.session_id, consentGrantedAt: consentGrantedAt ?? undefined });
    });
    return () => cancelAnimationFrame(frame);
  }, [phase, research, consentGrantedAt]);

  async function begin() {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError("");
    try {
      const participantId = researchParticipantId();
      const consent = await grantAiSummaryResearchConsent(participantId);
      setConsentGrantedAt(consent.granted_at);
      const tokenPersisted = storeResearchDeletionToken(consent.deletion_token);
      setConsentActive(true);
      if (!tokenPersisted || !researchParticipantIdIsPersisted()) {
        try {
          await withdrawAiSummaryResearch(participantId, consent.deletion_token);
          clearResearchDeletionToken();
          setConsentActive(false);
          setConsentGrantedAt(null);
          setError("Для участия нужно разрешить сохранение research ID и кода удаления в browser storage. Согласие отозвано.");
        } catch {
          setError("Browser storage недоступен, и согласие пока не удалось отозвать. Не закрывайте страницу и повторите отзыв.");
        }
        return;
      }
      const created = await startAiSummaryResearch("research-bond-v1", participantId);
      setResearch(created); setPhase("reading");
      void trackEvent("research_task_started", { variant: created.variant, task_id: created.task_id },
        { anonymousId: participantId, sessionId: created.session_id, consentGrantedAt: consent.granted_at });
    } catch { setError("Не удалось начать задание. Попробуйте ещё раз."); }
    finally { pending.current = false; setBusy(false); }
  }

  async function withdraw() {
    const deletionToken = researchDeletionToken();
    if (!deletionToken || pending.current) {
      setError("Код удаления недоступен. После очистки данных браузера удалить прежнее участие из этого браузера нельзя.");
      return;
    }
    pending.current = true; setBusy(true); setError("");
    try {
      await withdrawAiSummaryResearch(researchParticipantId(), deletionToken);
      clearResearchDeletionToken();
      setConsentActive(false);
      setConsentGrantedAt(null);
      setResearch(null); setAnswer(""); setRating(0); setPhase("withdrawn");
    } catch { setError("Не удалось отозвать согласие. Попробуйте ещё раз."); }
    finally { pending.current = false; setBusy(false); }
  }

  async function finish() {
    if (!research || !answer || !rating || pending.current) return;
    pending.current = true; setBusy(true); setError("");
    try {
      const result = await completeAiSummaryResearch(research.session_id,
        { answer_option: answer, usefulness_rating: rating, anonymous_id: researchParticipantId() });
      if (!result.data.saved) throw new Error("not saved");
      setPhase("done");
      void trackEvent("research_task_completed", { variant: research.variant },
        { anonymousId: researchParticipantId(), sessionId: research.session_id, consentGrantedAt: consentGrantedAt ?? undefined });
    } catch { setError("Не удалось сохранить результат. Сессия могла истечь или уже завершиться."); }
    finally { pending.current = false; setBusy(false); }
  }

  return <section className="mx-auto max-w-3xl space-y-4 rounded-lg border bg-white p-6">
    <h1 className="text-2xl font-bold">Исследование формата разбора</h1>
    <p>Учебный материал: вымышленная ситуация, без инвестиционных рекомендаций.</p>
    {error && <p role="alert" className="text-red-700">{error}</p>}
    {phase === "consent" && <>
      <p>Вы можете добровольно принять участие в исследовании формата синтетического задания FinPulse. Мы сохраняем
        вариант, длительность, корректность ответа и оценку полезности, а также события показа, начала и завершения
        задания. Они связаны с отдельным browser-local псевдонимным ID, не используемым обычной продуктовой аналитикой.
        Через 90 дней исследовательские записи перестают использоваться;
        ежедневная очистка обычно удаляет их в следующие 24 часа при работающем приложении. После простоя очистка
        запускается при восстановлении приложения. Вы можете отказаться от участия, отозвать согласие и запросить
        удаление связанных research-данных. Отказ не влияет на основную функциональность приложения.</p>
      <p>Сохраняются только вариант, длительность, корректность и оценка полезности; текст ответа не сохраняется.
        Задание действует один час.</p>
      <p>Для безопасного отзыва после закрытия страницы браузер должен сохранять research ID и код удаления.
        Без persistent browser storage задание не начнётся.</p>
      <button disabled={busy} onClick={() => void begin()}>Соглашаюсь и начинаю задание</button>
    </>}
    {phase === "reading" && research && <>
      <p>{research.material}</p>
      {research.analysis && <aside className="rounded bg-blue-50 p-4"><h2>Дополнительный разбор</h2>
        <p>{research.analysis}</p></aside>}
      <button onClick={() => setPhase("question")}>Перейти к вопросу</button>
    </>}
    {phase === "question" && research && <>
      <h2>{research.question}</h2>
      {research.options.map(option => <label key={option.id} className="block p-2">
        <input type="radio" name="answer" checked={answer === option.id}
          onChange={() => setAnswer(option.id)} /> {option.label}
      </label>)}
      <label className="block">Насколько полезен формат?
        <select value={rating} onChange={e => setRating(Number(e.target.value))}>
          <option value={0}>Выберите оценку</option>
          {[1, 2, 3, 4, 5].map(value => <option key={value} value={value}>{value}</option>)}
        </select>
      </label>
      <button disabled={busy || !answer || !rating} onClick={() => void finish()}>Завершить</button>
    </>}
    {(consentActive || phase === "reading" || phase === "question" || phase === "done") && <button disabled={busy}
      onClick={() => void withdraw()}>Отозвать согласие и удалить research-данные</button>}
    {phase === "done" && <p>Спасибо! Результат сохранён. Пилотные данные ещё не доказывают эффект формата.</p>}
    {phase === "withdrawn" && <p>Согласие отозвано, связанные research-данные удалены. Основная функциональность
      FinPulse остаётся доступной.</p>}
  </section>;
}
