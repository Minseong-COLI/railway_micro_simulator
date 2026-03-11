import { create } from 'zustand';

const getInitialTheme = () => {
  try {
    const saved = localStorage.getItem('theme');
    if (saved === 'light' || saved === 'dark') return saved;
  } catch { /* ignore */ }
  return 'dark';
};

const useThemeStore = create((set) => ({
  theme: getInitialTheme(),

  toggleTheme: () =>
    set((state) => {
      const next = state.theme === 'dark' ? 'light' : 'dark';
      try { localStorage.setItem('theme', next); } catch { /* ignore */ }
      document.documentElement.setAttribute('data-theme', next);
      return { theme: next };
    }),

  setTheme: (theme) => {
    try { localStorage.setItem('theme', theme); } catch { /* ignore */ }
    document.documentElement.setAttribute('data-theme', theme);
    set({ theme });
  },
}));

// Apply on load
document.documentElement.setAttribute('data-theme', getInitialTheme());

export default useThemeStore;
