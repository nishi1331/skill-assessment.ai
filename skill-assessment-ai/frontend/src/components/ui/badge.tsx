import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const badgeVariants = cva(
  'inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2',
  {
    variants: {
      variant: {
        default:
          'border-transparent bg-violet-600 text-white hover:bg-violet-700',
        secondary:
          'border-transparent bg-gray-200 text-gray-900 hover:bg-gray-300',
        destructive:
          'border-transparent bg-red-500 text-white hover:bg-red-600',
        outline: 'text-gray-700',
        novice: 'border-gray-300 bg-gray-100 text-gray-700',
        beginner: 'border-blue-300 bg-blue-100 text-blue-700',
        competent: 'border-yellow-300 bg-yellow-100 text-yellow-700',
        proficient: 'border-green-300 bg-green-100 text-green-700',
        expert: 'border-purple-300 bg-purple-100 text-purple-700',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}

export { Badge, badgeVariants };
