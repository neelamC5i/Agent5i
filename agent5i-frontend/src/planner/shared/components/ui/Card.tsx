import type { HTMLAttributes, ReactNode } from 'react';

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: 'default' | 'glass';
  className?: string;
  children: ReactNode;
}

const baseClasses = 'rounded-xl transition-all';

const variantClasses: Record<NonNullable<CardProps['variant']>, string> = {
  default:
    'bg-white border border-gray-200 shadow-sm',
  glass:
    'backdrop-blur-md bg-white/10 border border-white/20 shadow-md bg-gradient-to-br from-primary-500/5 via-accent-400/5 to-primary-500/10',
};

export function Card({
  variant = 'default',
  className = '',
  children,
  ...props
}: CardProps) {
  return (
    <div
      className={`${baseClasses} ${variantClasses[variant]} ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}
