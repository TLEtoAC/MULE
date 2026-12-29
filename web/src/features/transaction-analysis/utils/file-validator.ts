// File validation utility for CSV uploads
import { validateCSVColumns } from './csv-parser';
import type { FileValidationResult } from '../types';

const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50MB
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

    // Check file size
    if (file.size > MAX_FILE_SIZE) {
        errors.push(
            `File too large (${(file.size / 1024 / 1024).toFixed(2)}MB). Maximum size: 50MB`
        );
    }

    // If basic validation fails, return early
    if (errors.length > 0) {
        return { valid: false, errors, warnings };
    }

    // Read file content to validate columns
    try {
        const content = await readFileContent(file);
        const header = content.split('\n', 1)[0].replace(/\baccount_id\b/g, 'sender')
            .replace(/\b(counterparty_id|counterparty)\b/g, 'receiver');
        const columnValidation = validateCSVColumns(header, REQUIRED_COLUMNS);

        if (!columnValidation.valid) {
            errors.push(
                `CSV missing required columns: ${columnValidation.missing.join(', ')}. ` +
                `Expected: ${REQUIRED_COLUMNS.join(', ')}`
            );
        }

        // Check if file is empty
        const lines = content.split('\n').filter(line => line.trim());
        if (lines.length <= 1) {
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
 * Read file content as text
 */
function readFileContent(file: File): Promise<string> {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();

        reader.onload = (e) => {
            const content = e.target?.result;
            if (typeof content === 'string') {
                resolve(content);
            } else {
                reject(new Error('Failed to read file as text'));
            }
        };

        reader.onerror = () => {
            reject(new Error('File reading failed'));
        };

        reader.readAsText(file);
    });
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
