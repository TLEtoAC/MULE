// Keyboard controls hook for graph interaction
import { useEffect } from 'react';

interface KeyboardControlsConfig {
    onFocus?: () => void;
    onReset?: () => void;
    onToggleFilter?: () => void;
}

export function useKeyboardControls({
    onFocus,
    onReset,
    onToggleFilter
}: KeyboardControlsConfig) {
    useEffect(() => {
        const handleKeyDown = (e: KeyboardEvent) => {
            // Ignore if user is typing in an input
            if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
                return;
            }

            switch (e.key.toLowerCase()) {
                case 'f':
                    e.preventDefault();
                    onFocus?.();
                    break;
                case 'r':
                    e.preventDefault();
                    onReset?.();
                    break;
                case ' ':
                    e.preventDefault();
                    onToggleFilter?.();
                    break;
            }
        };

        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, [onFocus, onReset, onToggleFilter]);
}
