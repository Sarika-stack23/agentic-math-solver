import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import { getApiUrl, streamChat } from '../../lib/api';

type QuizTree = Record<string, Record<string, Record<string, string[]>>>;

interface QuizState {
  quizTree: QuizTree;
  selectedClass: string;
  selectedChapter: string;
  selectedExercise: string;
  selectedQuestionIndex: number;
  currentQuestionRaw: string;
  feedback: string;
  showStuckMenu: boolean;
}

export const NCERTQuizPanel: React.FC = () => {
  const { user } = useAuth();
  const [state, setState] = useState<QuizState>({
    quizTree: {},
    selectedClass: '',
    selectedChapter: '',
    selectedExercise: '',
    selectedQuestionIndex: 0,
    currentQuestionRaw: '',
    feedback: '',
    showStuckMenu: false,
  });
  const [isLoading, setIsLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(state.feedback);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  useEffect(() => {
    let active = true;
    const loadStructure = async () => {
      try {
        const res = await fetch(getApiUrl('/api/v1/quiz/structure'));
        if (!res.ok) throw new Error(`Failed to load quiz structure (HTTP ${res.status})`);
        const data: QuizTree = await res.json();
        if (!active) return;

        const classes = Object.keys(data).sort();
        const firstClass = classes[0] || '';
        const chaps = firstClass
          ? Object.keys(data[firstClass]).sort((a, b) => parseInt(a.replace('ch', ''), 10) - parseInt(b.replace('ch', ''), 10))
          : [];
        const firstChap = chaps[0] || '';
        const exs = firstChap ? Object.keys(data[firstClass][firstChap]).sort() : [];
        const firstEx = exs[0] || '';
        const qs = firstEx ? data[firstClass][firstChap][firstEx] : [];

        setLoadError(null);
        setState((prev) => ({
          ...prev,
          quizTree: data,
          selectedClass: firstClass,
          selectedChapter: firstChap,
          selectedExercise: firstEx,
          selectedQuestionIndex: 0,
          currentQuestionRaw: qs.length > 0 ? qs[0] : '',
        }));
      } catch (err: unknown) {
        if (!active) return;
        console.error(err);
        setLoadError(err instanceof Error ? err.message : 'Unable to load NCERT questions.');
      }
    };
    void loadStructure();
    return () => {
      active = false;
    };
  }, []);

  // Stable session per selected question so follow-ups ("I have a doubt", "Explain differently") keep context
  const questionSessionId = `quiz-${state.selectedClass}-${state.selectedChapter}-${state.selectedExercise}-${state.selectedQuestionIndex}`;

  const handleAction = async (action: string) => {
    if (!user) return;
    setIsLoading(true);

    const token = await user.getIdToken();
    const trackWeakness = async () => {
      try {
        await fetch(getApiUrl('/api/v1/progress/weakness'), {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ topic: state.selectedChapter }),
        });
      } catch (e) {
        console.error(e);
      }
    };

    const trackAccuracy = async (correct: boolean) => {
      try {
        await fetch(getApiUrl('/api/v1/progress/accuracy'), {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ correct }),
        });
      } catch (e) {
        console.error(e);
      }
    };

    const incrementProgress = async () => {
      try {
        await fetch(getApiUrl('/api/v1/progress/increment'), {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
        });
      } catch (e) {
        console.error(e);
      }
    };

    // Showing the stored answer should NOT increment "Total Solved"
    if (action.includes('Show me the full answer for this') || action.includes('Show me the full step-by-step answer')) {
      const parts = state.currentQuestionRaw.split(/\nAnswer:/i);
      if (parts.length > 1) {
        setState((prev) => ({ ...prev, feedback: '**Answer:** ' + parts[1].trim(), showStuckMenu: false }));
        setIsLoading(false);
        return;
      }
      action = 'Solve this problem and show the final answer';
    }

    if (
      action.toLowerCase().includes('hint') ||
      action.toLowerCase().includes('step') ||
      action.includes("I don't understand") ||
      action.includes('explain the underlying concept') ||
      action.includes('break down the formula')
    ) {
      void trackWeakness();
    }

    if (action === 'I understood it, thanks!') {
      await Promise.all([trackAccuracy(true), incrementProgress()]);
      setState((prev) => ({ ...prev, feedback: 'Great job! Keep up the good work. 💪', showStuckMenu: false }));
      setIsLoading(false);
      return;
    } else if (action === 'I still have a doubt, can you explain further?') {
      void trackAccuracy(false);
      void trackWeakness();
    }

    try {
      const questionText = state.currentQuestionRaw.split(/\nAnswer:/i)[0].trim();
      await streamChat({
        query: `Action: ${action}\nQuestion: ${questionText}`,
        sessionId: questionSessionId,
        token,
        onToken: (accumulated) => {
          setState((prev) => ({ ...prev, feedback: accumulated, showStuckMenu: false }));
        },
      });
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Failed to fetch response from AI.';
      console.error(e);
      const displayMsg = msg.startsWith('⚠️') ? msg : `⚠️ ${msg}`;
      setState((prev) => ({ ...prev, feedback: displayMsg, showStuckMenu: false }));
    } finally {
      setIsLoading(false);
    }
  };

  const formatKey = (k: string) => {
    if (k.startsWith('class_')) return `Class ${k.split('_')[1]}`;
    if (k.startsWith('ch')) return `Chapter ${k.replace('ch', '')}`;
    if (k.startsWith('ex')) return `Exercise ${k.replace('ex', '')}`;
    return k;
  };

  const handleClassChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const c = e.target.value;
    const chaps = Object.keys(state.quizTree[c] || {}).sort((a, b) => parseInt(a.replace('ch', ''), 10) - parseInt(b.replace('ch', ''), 10));
    const firstChap = chaps[0] || '';
    const exs = firstChap ? Object.keys(state.quizTree[c][firstChap] || {}).sort() : [];
    const firstEx = exs[0] || '';
    const qs = firstEx ? state.quizTree[c][firstChap][firstEx] : [];
    setState((prev) => ({ ...prev, selectedClass: c, selectedChapter: firstChap, selectedExercise: firstEx, selectedQuestionIndex: 0, currentQuestionRaw: qs.length > 0 ? qs[0] : '', feedback: '' }));
  };

  const handleChapterChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const ch = e.target.value;
    const exs = Object.keys(state.quizTree[state.selectedClass]?.[ch] || {}).sort();
    const firstEx = exs[0] || '';
    const qs = firstEx ? state.quizTree[state.selectedClass][ch][firstEx] : [];
    setState((prev) => ({ ...prev, selectedChapter: ch, selectedExercise: firstEx, selectedQuestionIndex: 0, currentQuestionRaw: qs.length > 0 ? qs[0] : '', feedback: '' }));
  };

  const handleExerciseChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const ex = e.target.value;
    const qs = state.quizTree[state.selectedClass]?.[state.selectedChapter]?.[ex] || [];
    setState((prev) => ({ ...prev, selectedExercise: ex, selectedQuestionIndex: 0, currentQuestionRaw: qs.length > 0 ? qs[0] : '', feedback: '' }));
  };

  const handleQuestionChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const qIdx = parseInt(e.target.value, 10);
    const qs = state.quizTree[state.selectedClass]?.[state.selectedChapter]?.[state.selectedExercise] || [];
    setState((prev) => ({ ...prev, selectedQuestionIndex: qIdx, currentQuestionRaw: qs[qIdx] || '', feedback: '' }));
  };

  const displayQuestion = state.currentQuestionRaw.split(/\nAnswer:/i)[0].trim();

  return (
    <div className="main-content" style={{ padding: '2rem', maxWidth: '1200px', margin: '0 auto', width: '100%' }}>
      <h2>📚 NCERT Practice</h2>
      <p style={{ color: 'hsl(var(--text-secondary))', marginBottom: '1.5rem' }}>Select a class, chapter, and exercise to practice NCERT questions.</p>

      {loadError && (
        <div className="glass" style={{ padding: '1rem', marginBottom: '1.5rem', border: '1px solid hsl(var(--danger))', color: 'hsl(var(--danger))' }}>
          ⚠️ {loadError}
        </div>
      )}

      {/* Selectors */}
      <div className="glass" style={{ padding: '1rem', display: 'flex', gap: '1rem', flexWrap: 'wrap', marginBottom: '1.5rem' }}>
        <select value={state.selectedClass} onChange={handleClassChange} className="btn btn-outline" style={{ flex: '1 1 150px', justifyContent: 'space-between' }}>
          {Object.keys(state.quizTree).sort().map((c) => <option key={c} value={c}>{formatKey(c)}</option>)}
        </select>

        <select value={state.selectedChapter} onChange={handleChapterChange} className="btn btn-outline" style={{ flex: '1 1 150px', justifyContent: 'space-between' }}>
          {Object.keys(state.quizTree[state.selectedClass] || {}).sort((a, b) => parseInt(a.replace('ch', ''), 10) - parseInt(b.replace('ch', ''), 10)).map((ch) => <option key={ch} value={ch}>{formatKey(ch)}</option>)}
        </select>

        <select value={state.selectedExercise} onChange={handleExerciseChange} className="btn btn-outline" style={{ flex: '1 1 150px', justifyContent: 'space-between' }}>
          {Object.keys(state.quizTree[state.selectedClass]?.[state.selectedChapter] || {}).sort().map((ex) => <option key={ex} value={ex}>{formatKey(ex)}</option>)}
        </select>

        <select value={state.selectedQuestionIndex} onChange={handleQuestionChange} className="btn btn-outline" style={{ flex: '1 1 150px', justifyContent: 'space-between' }}>
          {(state.quizTree[state.selectedClass]?.[state.selectedChapter]?.[state.selectedExercise] || []).map((q: string, idx: number) => {
            const qNumMatch = q.match(/Q\d+/);
            const label = qNumMatch ? qNumMatch[0] : `Question ${idx + 1}`;
            return <option key={idx} value={idx}>{label}</option>;
          })}
        </select>
      </div>

      <div className="glass" style={{ padding: '2rem', marginBottom: '1.5rem', minHeight: '200px', display: 'flex', alignItems: 'center', justifyContent: 'center', textAlign: 'center' }}>
        <div style={{ fontSize: '1.3rem', lineHeight: '1.6', width: '100%' }}>
          {displayQuestion ? <ReactMarkdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>{displayQuestion}</ReactMarkdown> : <i>{loadError ? 'Questions unavailable.' : 'Loading questions...'}</i>}
        </div>
      </div>

      <div style={{ display: 'flex', gap: '1rem', marginBottom: '1.5rem', flexWrap: 'wrap', justifyContent: 'center' }}>
        <button type="button" className="btn btn-outline" onClick={() => void handleAction('Give me a small hint to start solving this')} disabled={isLoading || !displayQuestion}>💡 Hint</button>
        <button type="button" className="btn btn-outline" onClick={() => void handleAction('Show me the first step to solve this')} disabled={isLoading || !displayQuestion}>📖 Steps</button>
        <button type="button" className="btn btn-primary" onClick={() => void handleAction('Show me the full answer for this')} disabled={isLoading || !displayQuestion}>✅ Answer</button>
        <button type="button" className="btn btn-outline" onClick={() => setState((prev) => ({ ...prev, showStuckMenu: !prev.showStuckMenu }))} disabled={isLoading || !displayQuestion}>❓ Ask AI</button>
      </div>

      {state.showStuckMenu && (
        <div className="glass animate-fade-in" style={{ padding: '1.5rem', marginBottom: '1.5rem', backgroundColor: 'hsl(var(--bg-secondary))' }}>
          <h4 style={{ marginBottom: '1rem' }}>I&apos;m stuck because...</h4>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            <button type="button" className="btn btn-outline" onClick={() => void handleAction('explain the underlying concept')} style={{ justifyContent: 'flex-start' }}>I don&apos;t understand the underlying concept.</button>
            <button type="button" className="btn btn-outline" onClick={() => void handleAction('show me a similar solved example')} style={{ justifyContent: 'flex-start' }}>Can you show me a similar solved example?</button>
            <button type="button" className="btn btn-outline" onClick={() => void handleAction('simplify the wording of the question')} style={{ justifyContent: 'flex-start' }}>Can you simplify the wording of the question?</button>
            <button type="button" className="btn btn-outline" onClick={() => void handleAction('break down the formula needed for this')} style={{ justifyContent: 'flex-start' }}>Break down the formula needed for this.</button>
          </div>
        </div>
      )}

      {state.feedback && (
        <div className="glass animate-fade-in" style={{ padding: '1.5rem', backgroundColor: 'hsla(var(--accent-primary), 0.1)', border: '1px solid hsla(var(--accent-primary), 0.2)', marginBottom: '3rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
            <h4>AI Response</h4>
            <button type="button" title="Copy Solution" onClick={handleCopy} style={{ background: 'transparent', border: 'none', color: copied ? 'hsl(var(--success))' : 'inherit', opacity: copied ? 1 : 0.6, cursor: 'pointer', transition: 'all 0.2s', display: 'flex', alignItems: 'center', gap: '4px' }}>
              {copied ? <span style={{ fontSize: '0.75rem' }}>Copied!</span> : <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>}
            </button>
          </div>
          <div className="handwritten-math">
            <ReactMarkdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>{state.feedback}</ReactMarkdown>
          </div>

          {!isLoading && (
            <div style={{ display: 'flex', gap: '0.5rem', marginTop: '1.5rem', flexWrap: 'wrap', borderTop: '1px solid rgba(255,255,255,0.1)', paddingTop: '1rem' }}>
              <button type="button" className="btn btn-outline" onClick={() => void handleAction('I understood it, thanks!')} style={{ fontSize: '0.9rem', padding: '0.5rem 1rem' }}>✅ Yes, got it!</button>
              <button type="button" className="btn btn-outline" onClick={() => void handleAction('I still have a doubt, can you explain further?')} style={{ fontSize: '0.9rem', padding: '0.5rem 1rem' }}>❓ I have a doubt</button>
              <button type="button" className="btn btn-outline" onClick={() => void handleAction('Can you explain this differently?')} style={{ fontSize: '0.9rem', padding: '0.5rem 1rem' }}>🔁 Explain differently</button>
              <button type="button" className="btn btn-outline" onClick={() => void handleAction('Show me the full step-by-step answer')} style={{ fontSize: '0.9rem', padding: '0.5rem 1rem' }}>✅ Full Answer</button>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
