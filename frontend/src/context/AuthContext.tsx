import React, { createContext, useContext, useEffect, useState } from 'react';
import {
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithPopup,
  signOut,
  type User,
} from 'firebase/auth';
import { auth, isFirebaseConfigured } from '../firebaseConfig';

interface AuthContextType {
  user: User | null;
  loading: boolean;
  error: string | null;
  signInWithGoogle: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType>({} as AuthContextType);

// Dev bypass is strictly compiled out of production builds (`import.meta.env.DEV === false`)
// and must also be explicitly opted in via `VITE_DEV_AUTH_BYPASS=true`.
const DEV_BYPASS_ENABLED =
  import.meta.env.DEV === true && import.meta.env.VITE_DEV_AUTH_BYPASS === 'true';

const devBypassUser = {
  uid: 'test-user-uid',
  email: 'dev@localhost',
  displayName: 'Local Dev User',
  getIdToken: async () => 'test-token',
} as unknown as User;

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(DEV_BYPASS_ENABLED ? devBypassUser : null);
  const [loading, setLoading] = useState<boolean>(!DEV_BYPASS_ENABLED && isFirebaseConfigured);
  const [error, setError] = useState<string | null>(
    !DEV_BYPASS_ENABLED && !isFirebaseConfigured
      ? 'Firebase authentication is not configured. Set VITE_FIREBASE_* environment variables.'
      : null
  );

  useEffect(() => {
    if (DEV_BYPASS_ENABLED || !auth) {
      setLoading(false);
      return;
    }

    const unsubscribe = onAuthStateChanged(
      auth,
      (firebaseUser) => {
        setUser(firebaseUser);
        setLoading(false);
      },
      (err) => {
        console.error('Auth state error:', err);
        setError('Failed to verify authentication session.');
        setLoading(false);
      }
    );

    return () => unsubscribe();
  }, []);

  const signInWithGoogle = async () => {
    setError(null);
    if (DEV_BYPASS_ENABLED) {
      setUser(devBypassUser);
      return;
    }
    if (!auth) {
      setError('Firebase authentication is not configured. Set VITE_FIREBASE_* environment variables.');
      return;
    }
    try {
      const provider = new GoogleAuthProvider();
      await signInWithPopup(auth, provider);
    } catch (err: unknown) {
      const code = (err as { code?: string })?.code || '';
      if (code === 'auth/popup-closed-by-user') {
        setError('Sign-in popup was closed before completing.');
      } else if (code === 'auth/popup-blocked') {
        setError('Sign-in popup was blocked by your browser. Please allow popups and try again.');
      } else if (code === 'auth/unauthorized-domain') {
        setError('This domain is not authorized for Google Sign-In in Firebase Console.');
      } else {
        console.error('Google Sign-In failed:', err);
        setError('Google Sign-In failed. Please try again.');
      }
    }
  };

  const logout = async () => {
    setError(null);
    if (DEV_BYPASS_ENABLED) {
      setUser(null);
      return;
    }
    if (!auth) {
      setUser(null);
      return;
    }
    try {
      await signOut(auth);
      setUser(null);
    } catch (err) {
      console.error('Sign out failed:', err);
      setError('Failed to sign out. Please try again.');
    }
  };

  return (
    <AuthContext.Provider value={{ user, loading, error, signInWithGoogle, logout }}>
      {!loading && children}
    </AuthContext.Provider>
  );
};

// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => useContext(AuthContext);
