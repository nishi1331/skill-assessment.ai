import { Check } from 'lucide-react';

interface Step {
  id: string;
  label: string;
  path: string;
}

const steps: Step[] = [
  { id: 'profile', label: 'Profile', path: '/' },
  { id: 'assessment', label: 'Assessment', path: '/assessment' },
  { id: 'results', label: 'Results', path: '/results' },
  { id: 'plan', label: 'Plan', path: '/results' }, // Same page, tab-based
  { id: 'practice', label: 'Practice', path: '/results' },
  { id: 'history', label: 'History', path: '/results' },
];

interface StepperProps {
  currentStep: number;
}

export function Stepper({ currentStep }: StepperProps) {
  return (
    <div className="w-full py-4">
      <div className="flex items-center justify-center">
        {steps.map((step, index) => (
          <div key={step.id} className="flex items-center">
            {/* Step circle */}
            <div className="flex flex-col items-center">
              <div
                className={`
                  w-10 h-10 rounded-full flex items-center justify-center border-2 transition-all
                  ${
                    index < currentStep
                      ? 'bg-green-600 border-green-600 text-white'
                      : index === currentStep
                      ? 'bg-violet-600 border-violet-600 text-white'
                      : 'bg-gray-200 border-gray-300 text-gray-500'
                  }
                `}
              >
                {index < currentStep ? (
                  <Check className="w-5 h-5" />
                ) : (
                  <span className="text-sm font-semibold">{index + 1}</span>
                )}
              </div>
              <span
                className={`
                  mt-2 text-xs font-medium
                  ${index <= currentStep ? 'text-gray-900' : 'text-gray-400'}
                `}
              >
                {step.label}
              </span>
            </div>

            {/* Connector line */}
            {index < steps.length - 1 && (
              <div
                className={`
                  w-10 md:w-14 h-0.5 mx-1 md:mx-2 transition-all
                  ${index < currentStep ? 'bg-green-600' : 'bg-gray-300'}
                `}
              />
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
