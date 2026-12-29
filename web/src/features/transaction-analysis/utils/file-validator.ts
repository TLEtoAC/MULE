// File validation utility for CSV uploads
import { validateCSVColumns } from './csv-parser';
import type { FileValidationResult } from '../types';

const REQUIRED_COLUMNS = ['sender', 'receiver', 'direction', 'amount', 'timestamp'];

/**
 * Validate uploaded file for CSV format, size, and required columns
 */
export async function validateFile(file: File): Promise<FileValidationResult> {
    const errors: string[] = [];
    const warnings: string[] = [];

    // Check file extension
    if (!file.name.toLowerCase().endsWith('.csv')) {
        errors.push('Invalid file type. Please upload a CSV file.');
    }

    // If basic validation fails, return early
    if (errors.length > 0) {
        return { valid: false, errors, warnings };
    }

    // Keep preflight memory bounded. The server validates every transaction.
    try {
        const content = await file.slice(0, 64 * 1024).text();
        if (!content.includes('\n') && file.size > 64 * 1024) {
            return { valid: false, errors: ['CSV header exceeds 64 KiB.'], warnings };
        }
        const header = content.split('\n', 1)[0].replace(/\baccount_id\b/g, 'sender')
            .replace(/\b(counterparty_id|counterparty)\b/g, 'receiver');
        const columnValidation = validateCSVColumns(header, REQUIRED_COLUMNS);

        if (!columnValidation.valid) {
            errors.push(
                `CSV missing required columns: ${columnValidation.missing.join(', ')}. ` +
                `Expected: ${REQUIRED_COLUMNS.join(', ')}`
            );
        }

        if (file.size <= 64 * 1024 && content.split('\n').filter(line => line.trim()).length <= 1) {
            errors.push('CSV file is empty or contains only headers.');
        }

    } catch (error) {
        errors.push(
            `Failed to read file: ${error instanceof Error ? error.message : 'Unknown error'}`
        );
    }

    return {
        valid: errors.length === 0,
        errors,
        warnings
    };
}

/**
 * Get example CSV format for user guidance
 */
export function getExampleCSVFormat(): string {
    return `sender,receiver,direction,amount,timestamp
ACC001,ACC002,out,1500.00,2024-01-15T10:30:00Z
ACC002,ACC003,out,750.50,2024-01-15T11:45:00Z
ACC003,ACC004,out,2000.00,2024-01-15T14:20:00Z`;
}
