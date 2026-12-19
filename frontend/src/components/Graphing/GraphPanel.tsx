import React, { useState, useMemo } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from 'recharts';
import * as math from 'mathjs';
import { getApiUrl } from '../../lib/api';

interface SymbolicResult {
  label: string;
  value: string;
  isError?: boolean;
}

export const GraphPanel: React.FC = () => {
  const [expression, setExpression] = useState('sin(x)');
  const [inputVal, setInputVal] = useState('sin(x)');
  const [domain, setDomain] = useState({ min: -10, max: 10 });
  const [symbolicResult, setSymbolicResult] = useState<SymbolicResult | null>(null);
  const [isComputing, setIsComputing] = useState(false);

  // Pure memo — zero React state side effects during render
  const { data, error } = useMemo(() => {
    if (!Number.isFinite(domain.min) || !Number.isFinite(domain.max) || domain.min >= domain.max) {
      return { data: [], error: 'Minimum x must be less than maximum x.' };
    }
    try {
      const compiled = math.compile(expression);
      const points: { x: number; y: number }[] = [];
      const steps = 150;
      const step = (domain.max - domain.min) / steps;

      for (let i = 0; i <= steps; i++) {
        const x = domain.min + i * step;
        try {
          const y = compiled.evaluate({ x });
          if (typeof y === 'number' && !isNaN(y) && isFinite(y)) {
            const cappedY = Math.max(-50, Math.min(50, y));
            points.push({ x: Number(x.toFixed(2)), y: Number(cappedY.toFixed(2)) });
          }
        } catch {
          // Skip undefined points
        }
      }
      return { data: points, error: points.length === 0 ? 'No real points in this domain.' : '' };
    } catch (e: unknown) {
      return {
        data: [],
        error: e instanceof Error ? e.message : 'Invalid mathematical expression',
      };
    }
  }, [expression, domain]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setExpression(inputVal);
    setSymbolicResult(null);
  };

  const runSymbolic = async (operation: 'differentiate' | 'integrate' | 'solve' | 'simplify', label: string) => {
    setIsComputing(true);
    try {
      const res = await fetch(getApiUrl('/api/v1/symbolic'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ expression, operation }),
      });
      const body = await res.json();
      if (!res.ok) {
        setSymbolicResult({
          label,
          value: body?.detail || body?.error || `HTTP ${res.status}`,
          isError: true,
        });
        return;
      }
      setSymbolicResult({ label, value: String(body.result) });
    } catch (err: unknown) {
      setSymbolicResult({
        label,
        value: err instanceof Error ? err.message : 'Error computing symbolic result.',
        isError: true,
      });
    } finally {
      setIsComputing(false);
    }
  };

  return (
    <div className="main-content" style={{ padding: '2rem', maxWidth: '1200px', margin: '0 auto', width: '100%', height: '100%', display: 'flex', flexDirection: 'column', overflowY: 'auto' }}>
      <h2 style={{ marginBottom: '1.5rem' }}>📈 Interactive Graphing</h2>

      <div className="glass" style={{ padding: '1.5rem', marginBottom: '1.5rem', display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
        <div style={{ flex: 1, minWidth: '280px' }}>
          <h3 style={{ marginBottom: '1rem', fontSize: '1.1rem' }}>Graphing</h3>
          <form onSubmit={handleSubmit} style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <label style={{ fontWeight: 'bold' }}>f(x) = </label>
            <input
              type="text"
              className="input"
              style={{ flex: 1, minWidth: '160px' }}
              value={inputVal}
              onChange={(e) => setInputVal(e.target.value)}
              placeholder="e.g. x^2 + 2*x - 1"
            />
            <button type="submit" className="btn btn-primary">Plot</button>
          </form>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginTop: '0.75rem', fontSize: '0.85rem', color: 'hsl(var(--text-secondary))' }}>
            <label>x min:</label>
            <input
              type="number"
              className="input"
              style={{ width: '80px', padding: '0.35rem 0.5rem' }}
              value={domain.min}
              onChange={(e) => setDomain((d) => ({ ...d, min: Number(e.target.value) }))}
            />
            <label>x max:</label>
            <input
              type="number"
              className="input"
              style={{ width: '80px', padding: '0.35rem 0.5rem' }}
              value={domain.max}
              onChange={(e) => setDomain((d) => ({ ...d, max: Number(e.target.value) }))}
            />
          </div>
          {error && <p style={{ color: 'hsl(var(--danger))', marginTop: '0.5rem', fontSize: '0.9rem' }}>{error}</p>}
        </div>

        <div style={{ flex: 1, minWidth: '280px', borderLeft: '1px solid hsl(var(--border))', paddingLeft: '1rem' }}>
          <h3 style={{ marginBottom: '1rem', fontSize: '1.1rem' }}>⚡ Symbolic Compute</h3>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-outline" disabled={isComputing} onClick={() => void runSymbolic('differentiate', 'Derivative')}>d/dx</button>
            <button type="button" className="btn btn-outline" disabled={isComputing} onClick={() => void runSymbolic('integrate', 'Integral')}>∫ dx</button>
            <button type="button" className="btn btn-outline" disabled={isComputing} onClick={() => void runSymbolic('solve', 'Roots (f(x)=0)')}>Solve f(x)=0</button>
            <button type="button" className="btn btn-outline" disabled={isComputing} onClick={() => void runSymbolic('simplify', 'Simplified')}>Simplify</button>
          </div>
          {symbolicResult ? (
            <div
              style={{
                marginTop: '0.75rem',
                padding: '0.75rem',
                borderRadius: '8px',
                backgroundColor: symbolicResult.isError ? 'hsla(var(--danger), 0.1)' : 'hsla(var(--accent-primary), 0.1)',
                border: `1px solid ${symbolicResult.isError ? 'hsl(var(--danger))' : 'hsla(var(--accent-primary), 0.3)'}`,
                color: symbolicResult.isError ? 'hsl(var(--danger))' : 'inherit',
                fontFamily: 'monospace',
                fontSize: '0.9rem',
                wordBreak: 'break-word',
              }}
            >
              <strong>{symbolicResult.label}:</strong> {symbolicResult.value}
            </div>
          ) : (
            <p style={{ color: 'hsl(var(--text-secondary))', fontSize: '0.85rem', marginTop: '0.5rem' }}>
              Computes exact symbolic math for the current <code>f(x)</code> using SymPy.
            </p>
          )}
        </div>
      </div>

      <div className="glass" style={{ flex: 1, padding: '1rem', minHeight: '360px', display: 'flex', justifyContent: 'center', alignItems: 'center' }}>
        {data.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 20, right: 30, left: 20, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
              <XAxis
                dataKey="x"
                type="number"
                domain={['dataMin', 'dataMax']}
                stroke="hsl(var(--text-secondary))"
                tickFormatter={(val) => val.toFixed(1)}
              />
              <YAxis stroke="hsl(var(--text-secondary))" domain={['auto', 'auto']} />
              <Tooltip
                contentStyle={{ backgroundColor: 'hsl(var(--bg-secondary))', border: '1px solid hsl(var(--border))', borderRadius: '8px' }}
                labelFormatter={(val) => `x = ${val}`}
                formatter={(val: unknown) => [`y = ${val}`, '']}
              />
              <ReferenceLine y={0} stroke="rgba(255,255,255,0.3)" />
              <ReferenceLine x={0} stroke="rgba(255,255,255,0.3)" />
              <Line
                type="monotone"
                dataKey="y"
                stroke="hsl(var(--accent-primary))"
                strokeWidth={3}
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <p style={{ color: 'hsl(var(--text-secondary))' }}>No data to display. Please check your expression.</p>
        )}
      </div>
    </div>
  );
};
