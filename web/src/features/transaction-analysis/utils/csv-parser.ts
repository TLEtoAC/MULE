// CSV parsing utility with async support and error handling

export interface CSVParseResult<T> {
    data: T[];
    errors: Array<{ row: number; message: string }>;
}

/**
 * Parse CSV content into typed objects
 * @param content - Raw CSV string content
 * @param options - Parsing options
 * @returns Parsed data array with errors
 */
export async function parseCSV<T>(
    content: string,
    options: { skipErrors?: boolean } = {}
): Promise<CSVParseResult<T>> {
    return new Promise((resolve) => {
        // Use setTimeout to make parsing async and prevent UI blocking
        setTimeout(() => {
            const result = parseCSVSync<T>(content, options);
            resolve(result);
        }, 0);
    });
}

/**
 * Synchronous CSV parser (used internally by async version)
 */
function parseCSVSync<T>(
    content: string,
    options: { skipErrors?: boolean } = {}
): CSVParseResult<T> {
    const lines = content.split('\n').filter(line => line.trim());

    if (lines.length === 0) {
        return { data: [], errors: [] };
    }

    const headers = parseCSVLine(lines[0]);
    const data: T[] = [];
    const errors: Array<{ row: number; message: string }> = [];

    for (let i = 1; i < lines.length; i++) {
        try {
            const values = parseCSVLine(lines[i]);

            if (values.length !== headers.length) {
                const error = {
                    row: i + 1,
                    message: `Column count mismatch. Expected ${headers.length}, got ${values.length}`
                };
                errors.push(error);

                if (!options.skipErrors) {
                    continue;
                }
            }

            const row: any = {};
            headers.forEach((header, index) => {
                const value = values[index];
                // Try to parse as number if possible
                const numValue = parseFloat(value);
                row[header] = isNaN(numValue) ? value : numValue;
            });

            data.push(row as T);
        } catch (error) {
            errors.push({
                row: i + 1,
                message: error instanceof Error ? error.message : 'Unknown parsing error'
            });

            if (!options.skipErrors) {
                continue;
            }
        }
    }

    return { data, errors };
}

/**
 * Parse a single CSV line, handling quoted values
 */
function parseCSVLine(line: string): string[] {
    const result: string[] = [];
    let current = '';
    let inQuotes = false;

    for (let i = 0; i < line.length; i++) {
        const char = line[i];

        if (char === '"') {
            inQuotes = !inQuotes;
        } else if (char === ',' && !inQuotes) {
            result.push(current.trim());
            current = '';
        } else {
            current += char;
        }
    }

    result.push(current.trim());
    return result;
}

// Match whole headers only. Extra fields such as "sender_branch" are ignored.
const aliases = new Map([
    ['account_id', 'sender'],
    ['counterparty', 'receiver'],
    ['counterparty_id', 'receiver'],
    ['receiever', 'receiver'],
]);

export function detectColumns(header: string) {
    const required = ['sender', 'receiver', 'direction', 'amount', 'timestamp'];
    const matches = new Map<string, string>();
    const errors: string[] = [];
    const headers = parseCSVLine(header);
    for (const name of headers) {
        const key = name.trim().toLowerCase().replace(/[\s-]+/g, '_');
        const field = aliases.get(key) ?? key;
        if (!required.includes(field) && field !== 'label') continue;
        if (matches.has(field)) {
            errors.push(`Multiple columns match ${field}. Keep just one of them.`);
        }
        matches.set(field, name);
    }
    const missing = required.filter(field => !matches.has(field));
    if (missing.length) errors.push(`Missing required columns: ${missing.join(', ')}.`);
    return { errors, selected: [...matches.values()], ignored: headers.length - matches.size };
}
