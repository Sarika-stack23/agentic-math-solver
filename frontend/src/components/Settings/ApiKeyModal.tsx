import React, { useState } from 'react';
import { KeyRound, X, Check } from 'lucide-react';
import { getStoredGeminiKey, setStoredGeminiKey } from '../../lib/api';

interface ApiKeyModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const ApiKeyModal: React.FC<ApiKeyModalProps> = ({ isOpen, onClose }) => {
  const [apiKey, setApiKey] = useState<string>(() => getStoredGeminiKey());
  const [saved, setSaved] = useState(false);

  if (!isOpen) return null;

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    setStoredGeminiKey(apiKey);
    setSaved(true);
    setTimeout(() => {
      setSaved(false);
      onClose();
    }, 600);
  };

  const handleClear = () => {
    setApiKey('');
    setStoredGeminiKey('');
    setSaved(false);
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 1000,
        padding: '1rem',
      }}
      onClick={onClose}
    >
      <div
        className="glass animate-fade-in"
        style={{ width: '100%', maxWidth: '460px', padding: '1.5rem', borderRadius: '12px' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <KeyRound size={20} color="hsl(var(--accent-primary))" />
            <h3 style={{ margin: 0, fontSize: '1.15rem' }}>API Key Settings (BYOK)</h3>
          </div>
          <button
            type="button"
            className="btn btn-outline"
            onClick={onClose}
            style={{ border: 'none', padding: '4px' }}
            aria-label="Close settings"
          >
            <X size={20} />
          </button>
        </div>

        <p style={{ color: 'hsl(var(--text-secondary))', fontSize: '0.9rem', marginBottom: '1rem', lineHeight: 1.5 }}>
          Optionally provide your own Google Gemini API key. It is stored only in your browser&apos;s{' '}
          <code>localStorage</code> and sent via the <code>X-Gemini-API-Key</code> header for chat, quiz, and vision requests.
        </p>

        <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <input
            type="password"
            className="input"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="AIza... (leave empty to use server key)"
            autoComplete="off"
          />
          <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end' }}>
            <button type="button" className="btn btn-outline" onClick={handleClear}>
              Clear
            </button>
            <button type="submit" className="btn btn-primary" style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              {saved ? <><Check size={16} /> Saved</> : 'Save Key'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
