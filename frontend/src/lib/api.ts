/**
 * Centralized API URL helper and buffered SSE stream parser.
 */

export const GEMINI_KEY_STORAGE = 'custom_gemini_api_key';

export function getApiBaseUrl(): string {
  const raw = (import.meta.env.VITE_API_URL || '').trim();
  if (!raw) {
    throw new Error('VITE_API_URL is not configured. Please check your environment settings.');
  }
  return raw.replace(/\/+$/, '');
}

export function getApiUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${getApiBaseUrl()}${normalizedPath}`;
}

export function getStoredGeminiKey(): string {
  try {
    return (localStorage.getItem(GEMINI_KEY_STORAGE) || '').trim();
  } catch {
    return '';
  }
}

export function setStoredGeminiKey(key: string): void {
  const trimmed = key.trim();
  if (trimmed) {
    localStorage.setItem(GEMINI_KEY_STORAGE, trimmed);
  } else {
    localStorage.removeItem(GEMINI_KEY_STORAGE);
  }
}

export interface StreamChatOptions {
  query: string;
  sessionId: string;
  token: string;
  onToken: (accumulated: string, delta: string) => void;
  signal?: AbortSignal;
}

/**
 * Stream responses from POST /api/v1/chat/stream with proper UTF-8 and line buffering.
 * Throws on non-2xx responses or explicit SSE error events so callers never treat
 * failures as solved problems.
 */
export async function streamChat({
  query,
  sessionId,
  token,
  onToken,
  signal,
}: StreamChatOptions): Promise<string> {
  const customKey = getStoredGeminiKey();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`,
  };
  if (customKey) {
    headers['X-Gemini-API-Key'] = customKey;
  }

  const response = await fetch(getApiUrl('/api/v1/chat/stream'), {
    method: 'POST',
    headers,
    body: JSON.stringify({ query, session_id: sessionId }),
    signal,
  });

  if (!response.ok) {
    let detail = `Server returned HTTP ${response.status}`;
    try {
      const errBody = await response.json();
      if (errBody?.detail) detail = String(errBody.detail);
    } catch {
      // Ignore non-JSON error bodies
    }
    throw new Error(detail);
  }

  if (!response.body) {
    throw new Error('No readable stream received from server.');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';
  let accumulated = '';
  let streamError: string | null = null;
  let streamDone = false;

  const processLine = (rawLine: string) => {
    const line = rawLine.trimEnd();
    if (!line.startsWith('data:')) return;
    const data = line.slice(5).trimStart();
    if (data === '[DONE]') {
      streamDone = true;
      return;
    }

    let delta = data;
    try {
      const parsed = JSON.parse(data);
      if (parsed && parsed.type === 'error') {
        streamError = parsed.content || 'AI streaming failed.';
        return;
      }
      if (parsed && typeof parsed.content === 'string') {
        delta = parsed.content;
      }
    } catch {
      // Plain text SSE data fallback
    }

    accumulated += delta;
    onToken(accumulated, delta);
  };

  while (!streamDone) {
    const { value, done } = await reader.read();
    if (done) {
      buffer += decoder.decode();
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() ?? '';
    for (const line of lines) {
      processLine(line);
      if (streamDone) break;
    }
  }

  if (buffer.trim()) {
    processLine(buffer);
  }

  if (streamError) {
    throw new Error(streamError);
  }

  return accumulated;
}
