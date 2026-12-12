import React, { useState } from 'react';
import { Sun, Moon } from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';

export function ThemeToggle({ style = {}, className = '' }) {
  const { theme, toggleTheme } = useTheme();
  const isLight = theme === 'light';
  const [hovered, setHovered] = useState(false);

  return (
    <button
      type="button"
      onClick={toggleTheme}
      title={isLight ? 'Switch to Dark Mode' : 'Switch to Light Mode'}
      aria-label="Toggle theme"
      className={className}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: 'transparent',
        border: 'none',
        padding: '6px',
        color: hovered
          ? (isLight ? '#8b152b' : 'var(--color-primary)')
          : (isLight ? '#690e1f' : '#f0ceb3'),
        cursor: 'pointer',
        transition: 'color 0.18s ease, opacity 0.18s ease',
        flexShrink: 0,
        lineHeight: 1,
        ...style
      }}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      {isLight ? <Moon size={20} /> : <Sun size={20} />}
    </button>
  );
}
