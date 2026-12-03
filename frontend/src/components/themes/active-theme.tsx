import { ReactNode, createContext, useContext, useEffect } from 'react';
import { DEFAULT_THEME } from './theme.config';

type ThemeContextType = {
  activeTheme: string;
  setActiveTheme: (theme: string) => void;
};

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export function ActiveThemeProvider({
  children
}: {
  children: ReactNode;
  initialTheme?: string;
}) {
  const activeTheme = DEFAULT_THEME;

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', DEFAULT_THEME);
    document.documentElement.classList.remove('dark');
  }, []);

  return (
    <ThemeContext.Provider
      value={{
        activeTheme,
        setActiveTheme: () => {
          // Locked to Light Green
        }
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
}

export function useThemeConfig() {
  const context = useContext(ThemeContext);
  if (context === undefined) {
    throw new Error('useThemeConfig must be used within an ActiveThemeProvider');
  }
  return context;
}
