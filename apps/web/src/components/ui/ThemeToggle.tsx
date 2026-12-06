import * as React from 'react';
import { Moon, Sun } from 'lucide-react';
import { Button } from './button';

const STORAGE_KEY = 'sms_sentinel_theme';

function applyTheme(light: boolean) {
  document.documentElement.classList.toggle('light', light);
  document.body.classList.toggle('theme-light', light);
}

/** Alterna claro y oscuro y recuerda la elección (DESIGN.md 5.2). */
export function ThemeToggle() {
  const [light, setLight] = React.useState(() => localStorage.getItem(STORAGE_KEY) === 'light');

  React.useEffect(() => {
    applyTheme(light);
    localStorage.setItem(STORAGE_KEY, light ? 'light' : 'dark');
  }, [light]);

  return (
    <Button
      variant="icon"
      size="md"
      aria-label={light ? 'Cambiar a modo oscuro' : 'Cambiar a modo claro'}
      onClick={() => setLight((current) => !current)}
    >
      {light ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
    </Button>
  );
}
