import { useEffect, useState } from 'react';
import { ErrorText, button, panel } from './ui';
import { call } from './api';

const KEY = 'safety-quiz';
const dayBefore = iso => new Date(Date.parse(iso) - 86400000).toISOString().slice(0, 10);

export default function Quiz() {
  const [quiz, setQuiz] = useState(null);
  const [picked, setPicked] = useState({});
  const [error, setError] = useState('');
  const [record, setRecord] = useState(() => JSON.parse(localStorage.getItem(KEY) || '{"streak":0}'));
  useEffect(() => { call('/quiz').then(setQuiz).catch(e => setError(e.message)); }, []);

  const finished = quiz && Object.keys(picked).length === quiz.questions.length;
  const score = quiz ? quiz.questions.filter((q, i) => picked[i] === q.answer).length : 0;
  function answer(i, j) {
    const next = { ...picked, [i]: j };
    setPicked(next);
    if (Object.keys(next).length < quiz.questions.length || record.last === quiz.date) return;
    const saved = { last: quiz.date, streak: record.last === dayBefore(quiz.date) ? record.streak + 1 : 1 };
    localStorage.setItem(KEY, JSON.stringify(saved));
    setRecord(saved);
  }

  if (error) return <ErrorText message={error} />;
  if (!quiz) return <p>Loading today's quiz…</p>;
  return <div className="space-y-5">
    <p className="text-gray-300">3 questions a day · Streak: <b className="text-[#6FFAFF]">{record.streak} day(s)</b></p>
    {quiz.questions.map((q, i) => <div key={q.question} className={panel + ' space-y-3'}>
      <p className="font-semibold">{i + 1}. {q.question}</p>
      <div className="flex flex-col gap-2">{q.options.map((option, j) => {
        const chosen = picked[i] === j, done = picked[i] !== undefined;
        const tone = done && j === q.answer ? 'border-emerald-400 bg-emerald-400/10' : chosen ? 'border-red-400 bg-red-500/10' : 'border-white/20';
        return <button key={option} disabled={done} onClick={() => answer(i, j)}
          className={'text-left border rounded-xl px-4 py-3 ' + tone}>{option}</button>;
      })}</div>
      {picked[i] !== undefined && <p className="text-sm text-gray-300">{q.explanation}</p>}
    </div>)}
    {finished && <div className={panel}>
      <p className="text-xl font-semibold">You scored {score} / {quiz.questions.length}</p>
      <p className="text-gray-300 mt-1">Come back tomorrow for new questions. Share what you learned with your family.</p>
      <button className={button + ' mt-4'} onClick={() => navigator.share?.({ title: 'Scam safety quiz', url: location.href })}>Share</button>
    </div>}
  </div>;
}
