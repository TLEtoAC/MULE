// Error logging utility
import type { ErrorLog } from '../types';

/**
 * Log error with context
 */
export function logError(error: ErrorLog): void {
    console.error('[Detectra Transaction Analysis]', {
        timestamp: new Date(error.timestamp).toISOString(),
        category: error.category,
        severity: error.severity,
        message: error.message,
        stack: error.stack,
        context: error.context
    });

    // Future: Send to analytics service for critical errors
    if (error.severity === 'critical') {
        // Could integrate with error tracking service
    }
}

/**
 * Create error log from Error object
 */
export function createErrorLog(
    error: Error,
    category: ErrorLog['category'],
    severity: ErrorLog['severity'] = 'error',
    context: Record<string, any> = {}
): ErrorLog {
    return {
        timestamp: Date.now(),
        category,
        severity,
        message: error.message,
        stack: error.stack,
        context
    };
}
