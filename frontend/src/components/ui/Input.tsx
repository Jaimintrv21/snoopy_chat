import { type InputHTMLAttributes, forwardRef } from "react";

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, className = "", ...props }, ref) => {
    return (
      <div className="flex flex-col gap-1.5">
        {label && (
          <label className="text-sm font-medium text-text-primary">{label}</label>
        )}
        <input
          ref={ref}
          className={`h-10 px-4 rounded-pill bg-bg border border-border-subtle text-text-primary placeholder:text-text-muted text-sm transition-colors duration-150 focus:border-btn-primary focus:outline-none ${error ? "border-status-danger-text" : ""} ${className}`}
          {...props}
        />
        {error && (
          <span className="text-xs text-status-danger-text">{error}</span>
        )}
      </div>
    );
  },
);

Input.displayName = "Input";
