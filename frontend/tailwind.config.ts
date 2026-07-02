import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        'bg-dark': 'var(--bg-dark)',
        'bg-card': 'var(--bg-card)',
        'bg-sidebar': 'var(--bg-sidebar)',
        'border-color': 'var(--border-color)',
        'border-accent': 'var(--border-accent)',
        'primary': 'var(--primary)',
        'primary-hover': 'var(--primary-hover)',
        'primary-glow': 'var(--primary-glow)',
        'success': 'var(--success)',
        'warning': 'var(--warning)',
        'text-main': 'var(--text-main)',
        'text-muted': 'var(--text-muted)',
        'text-dark': 'var(--text-dark)',
      },
      fontFamily: {
        heading: ['var(--font-heading)'],
        body: ['var(--font-body)'],
        mono: ['var(--font-mono)'],
      }
    },
  },
  plugins: [],
};
export default config;
