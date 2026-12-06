import animate from 'tailwindcss-animate';

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        // Paleta Canónica Oficial (DESIGN.md)
        sentinel: {
          dark: '#2b2d42',
          gray: '#8d99ae',
          white: '#edf2f4',
          danger: '#ef233c',
          primary: '#4361ee',
          canvasDark: '#1e2030',
          cardSubtleDark: '#232537',
          canvasLight: '#edf2f4',
          cardLight: '#ffffff',
          cardSubtleLight: '#f4f7f8',
          phishDarkBg: '#3a1017',
          phishLightBg: '#ffebee',
          hamDarkBg: '#1c2e28',
          hamLightBg: '#e8f0fe',
        },
        // Tokens Semánticos Dinámicos
        surface: {
          canvas: 'var(--surface-canvas)',
          card: 'var(--surface-card)',
          subtle: 'var(--surface-subtle)',
        },
        border: {
          DEFAULT: 'var(--border)',
          subtle: 'var(--border-subtle)',
          control: 'var(--border-control)',
          prominent: 'var(--border-prominent)',
        },
        text: {
          primary: 'var(--text-primary)',
          secondary: 'var(--text-secondary)',
          muted: 'var(--text-muted)',
        },
        // Variables de shadcn/ui mapeadas a los tokens de DESIGN.md (3.7)
        background: 'var(--background)',
        foreground: 'var(--foreground)',
        input: 'var(--input)',
        ring: 'var(--ring)',
        card: { DEFAULT: 'var(--card)', foreground: 'var(--card-foreground)' },
        popover: { DEFAULT: 'var(--popover)', foreground: 'var(--popover-foreground)' },
        primary: {
          DEFAULT: 'var(--primary)',
          hover: 'var(--primary-hover)',
          foreground: 'var(--primary-foreground)',
        },
        secondary: { DEFAULT: 'var(--secondary)', foreground: 'var(--secondary-foreground)' },
        muted: { DEFAULT: 'var(--muted)', foreground: 'var(--muted-foreground)' },
        accent: { DEFAULT: 'var(--accent)', foreground: 'var(--accent-foreground)' },
        destructive: {
          DEFAULT: 'var(--destructive)',
          hover: 'var(--danger-hover)',
          foreground: 'var(--destructive-foreground)',
        },
        canvas: 'var(--canvas)',
        subtle: 'var(--subtle)',
        link: 'var(--link)',
        threat: {
          fill: 'var(--threat-fill)',
          border: 'var(--threat-border)',
          text: 'var(--threat-text)',
        },
        safe: {
          fill: 'var(--safe-fill)',
          border: 'var(--safe-border)',
          text: 'var(--safe-text)',
        },
        brand: {
          primary: 'var(--brand-primary)',
          primaryHover: 'var(--brand-primary-hover)',
          danger: 'var(--brand-danger)',
          dark: 'var(--brand-dark)',
          gray: 'var(--brand-gray)',
          light: 'var(--brand-light)',
        },
      },
      borderRadius: {
        sm: '4px',
        md: 'var(--radius)',
        lg: 'var(--radius-card)',
      },
      maxWidth: {
        content: '1152px',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
      },
    },
  },
  plugins: [animate],
};
