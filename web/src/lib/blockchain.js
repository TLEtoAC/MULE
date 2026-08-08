/**
 * DETECTRA Blockchain Service
 * Client-side blockchain simulation with SHA-256 cryptographic hashing.
 * Provides: Immutable Audit Ledger, Mule Blacklist Consortium, Crypto On/Off-Ramp Tracking
 * 
 * In production, this would connect to Hyperledger Fabric or an Ethereum smart contract.
 * For this demo, we simulate a fully functional local chain using the Web Crypto API.
 */

// ─── SHA-256 Hashing via Web Crypto API ────────────────────────────────
async function sha256(data) {
    const encoder = new TextEncoder();
    const buffer = await crypto.subtle.digest('SHA-256', encoder.encode(data));
    return Array.from(new Uint8Array(buffer)).map(b => b.toString(16).padStart(2, '0')).join('');
}

// ─── Block Structure ───────────────────────────────────────────────────
class Block {
    constructor(index, timestamp, data, previousHash = '') {
        this.index = index;
        this.timestamp = timestamp;
        this.data = data;
        this.previousHash = previousHash;
        this.nonce = 0;
        this.hash = '';
    }

    async calculateHash() {
        const content = this.index + this.previousHash + this.timestamp + JSON.stringify(this.data) + this.nonce;
        return await sha256(content);
    }

    async mineBlock(difficulty = 2) {
        const target = Array(difficulty + 1).join('0');
        while (this.hash.substring(0, difficulty) !== target) {
            this.nonce++;
            this.hash = await this.calculateHash();
        }
    }
}

// ─── Blockchain Chain ──────────────────────────────────────────────────
class Blockchain {
    constructor(name) {
        this.name = name;
        this.chain = [];
        this.difficulty = 2;
        this.pending = [];
        this._initialized = false;
    }

    async init() {
        if (this._initialized) return;
        // Load from localStorage or create genesis block
        const stored = localStorage.getItem(`detectra_chain_${this.name}`);
        if (stored) {
            try {
                this.chain = JSON.parse(stored);
            } catch {
                this.chain = [];
            }
        }
        if (this.chain.length === 0) {
            const genesis = new Block(0, new Date().toISOString(), { type: 'GENESIS', message: `DETECTRA ${this.name} Chain Initialized` }, '0');
            await genesis.mineBlock(this.difficulty);
            this.chain.push({
                index: genesis.index,
                timestamp: genesis.timestamp,
                data: genesis.data,
                previousHash: genesis.previousHash,
                hash: genesis.hash,
                nonce: genesis.nonce,
            });
            this._persist();
        }
        this._initialized = true;
    }

    getLatestBlock() {
        return this.chain[this.chain.length - 1];
    }

    async addBlock(data) {
        await this.init();
        const prev = this.getLatestBlock();
        const block = new Block(this.chain.length, new Date().toISOString(), data, prev.hash);
        await block.mineBlock(this.difficulty);
        const serialized = {
            index: block.index,
            timestamp: block.timestamp,
            data: block.data,
            previousHash: block.previousHash,
            hash: block.hash,
            nonce: block.nonce,
        };
        this.chain.push(serialized);
        this._persist();
        return serialized;
    }

    async verifyChain() {
        await this.init();
        for (let i = 1; i < this.chain.length; i++) {
            const current = this.chain[i];
            const previous = this.chain[i - 1];

            // Verify link
            if (current.previousHash !== previous.hash) {
                return { valid: false, brokenAt: i, reason: 'Previous hash mismatch' };
            }

            // Verify hash integrity
            const block = new Block(current.index, current.timestamp, current.data, current.previousHash);
            block.nonce = current.nonce;
            const recalculated = await block.calculateHash();
            if (recalculated !== current.hash) {
                return { valid: false, brokenAt: i, reason: 'Hash integrity violation' };
            }
        }
        return { valid: true, blocks: this.chain.length };
    }

    getChain() {
        return [...this.chain];
    }

    getStats() {
        return {
            name: this.name,
            blocks: this.chain.length,
            latestHash: this.chain.length > 0 ? this.chain[this.chain.length - 1].hash : null,
            genesisHash: this.chain.length > 0 ? this.chain[0].hash : null,
        };
    }

    _persist() {
        try {
            localStorage.setItem(`detectra_chain_${this.name}`, JSON.stringify(this.chain));
        } catch { /* localStorage full or unavailable */ }
    }

    reset() {
        this.chain = [];
        this._initialized = false;
        localStorage.removeItem(`detectra_chain_${this.name}`);
    }
}

// ─── Chain Instances ───────────────────────────────────────────────────

// 1. Immutable Audit Ledger — stores hashes of all forensic actions
export const auditChain = new Blockchain('AUDIT_LEDGER');

// 3. Mule Blacklist Consortium — decentralized mule account registry
export const blacklistChain = new Blockchain('MULE_BLACKLIST');

// 4. Crypto Asset Tracking — on-ramp/off-ramp transaction registry
export const cryptoChain = new Blockchain('CRYPTO_TRACKER');


// ─── High-level API ────────────────────────────────────────────────────

/**
 * Option 1: Record a forensic audit action to the immutable ledger
 */
export async function recordAuditAction(action, user, details = {}) {
    const payload = {
        type: 'AUDIT_LOG',
        action,
        user,
        details,
        timestamp: new Date().toISOString(),
        contentHash: await sha256(JSON.stringify({ action, user, details })),
    };
    return await auditChain.addBlock(payload);
}

/**
 * Verify the entire audit chain integrity
 */
export async function verifyAuditChain() {
    return await auditChain.verifyChain();
}


/**
 * Option 3: Broadcast a confirmed mule account to the consortium blacklist
 */
export async function broadcastMuleAccount(accountId, bankName, muleScore, chainId, reportedBy = 'DETECTRA_SYSTEM') {
    const accountHash = await sha256(accountId);
    const payload = {
        type: 'MULE_BLACKLIST_ENTRY',
        accountHash, // Store hash, not raw ID, for privacy
        accountId,   // In production, this would NOT be stored — only the hash
        bankName,
        muleScore,
        chainId,
        reportedBy,
        timestamp: new Date().toISOString(),
        status: 'ACTIVE',
    };
    return await blacklistChain.addBlock(payload);
}

/**
 * Check if an account exists in the blacklist
 */
export async function checkBlacklistStatus(accountId) {
    await blacklistChain.init();
    const accountHash = await sha256(accountId);
    const chain = blacklistChain.getChain();
    const matches = chain.filter(block =>
        block.data?.type === 'MULE_BLACKLIST_ENTRY' && block.data?.accountHash === accountHash
    );
    return {
        isBlacklisted: matches.length > 0,
        entries: matches.map(m => ({
            blockIndex: m.index,
            timestamp: m.data.timestamp,
            bankName: m.data.bankName,
            muleScore: m.data.muleScore,
            chainId: m.data.chainId,
            reportedBy: m.data.reportedBy,
            blockHash: m.hash,
        })),
    };
}


/**
 * Option 4: Track a crypto on-ramp/off-ramp transaction
 */
export async function trackCryptoTransaction(txData) {
    const payload = {
        type: 'CRYPTO_TX',
        txType: txData.txType || 'ON_RAMP', // ON_RAMP | OFF_RAMP | TRANSFER
        fiatAmount: txData.fiatAmount,
        cryptoAmount: txData.cryptoAmount,
        cryptoCurrency: txData.cryptoCurrency || 'ETH',
        sourceAccount: txData.sourceAccount,
        destinationWallet: txData.destinationWallet,
        exchange: txData.exchange || 'Unknown',
        riskScore: txData.riskScore || 0,
        flagged: txData.flagged || false,
        timestamp: new Date().toISOString(),
        txHash: await sha256(JSON.stringify(txData)),
    };
    return await cryptoChain.addBlock(payload);
}

/**
 * Get all tracked crypto transactions
 */
export async function getCryptoTransactions() {
    await cryptoChain.init();
    const chain = cryptoChain.getChain();
    return chain
        .filter(block => block.data?.type === 'CRYPTO_TX')
        .map(block => ({
            blockIndex: block.index,
            blockHash: block.hash,
            ...block.data,
        }));
}


/**
 * Get stats for all three chains
 */
export async function getAllChainStats() {
    await auditChain.init();
    await blacklistChain.init();
    await cryptoChain.init();
    return {
        audit: auditChain.getStats(),
        blacklist: blacklistChain.getStats(),
        crypto: cryptoChain.getStats(),
    };
}

/**
 * Populate demo data for all chains
 */
export async function seedDemoData() {
    // Seed audit entries
    const auditActions = [
        { action: 'login', user: 'admin@detectra.gov', details: { ip: '10.0.1.45', method: 'biometric' } },
        { action: 'alert_escalated', user: 'investigator_1', details: { alert_id: 'ALT-4521', severity: 'critical' } },
        { action: 'sar_exported', user: 'compliance_officer', details: { sar_id: 'SAR-2026-0089', format: 'PDF' } },
        { action: 'account_frozen', user: 'rbi_regulator', details: { account: 'HDFC-ACC-7891', reason: 'Confirmed mule activity' } },
        { action: 'chain_investigation_opened', user: 'investigator_2', details: { chain_id: 12, nodes: 8 } },
    ];
    for (const a of auditActions) {
        await recordAuditAction(a.action, a.user, a.details);
    }

    // Seed mule blacklist entries
    const muleEntries = [
        { accountId: 'SBI-ACC-4412', bank: 'SBI', score: 0.94, chain: 3, reporter: 'SBI_AML_UNIT' },
        { accountId: 'HDFC-ACC-7891', bank: 'HDFC', score: 0.87, chain: 7, reporter: 'HDFC_FRAUD_DESK' },
        { accountId: 'PNB-ACC-2201', bank: 'PNB', score: 0.91, chain: 12, reporter: 'DETECTRA_AUTO' },
        { accountId: 'AXIS-ACC-5567', bank: 'AXIS', score: 0.78, chain: 5, reporter: 'RBI_CFMC' },
        { accountId: 'BOM-ACC-3340', bank: 'BOM', score: 0.82, chain: 9, reporter: 'BOM_VIGILANCE' },
    ];
    for (const m of muleEntries) {
        await broadcastMuleAccount(m.accountId, m.bank, m.score, m.chain, m.reporter);
    }

    // Seed crypto transactions
    const cryptoTxs = [
        { txType: 'ON_RAMP', fiatAmount: 250000, cryptoAmount: 1.45, cryptoCurrency: 'ETH', sourceAccount: 'SBI-ACC-4412', destinationWallet: '0x7a3b...f91e', exchange: 'WazirX', riskScore: 87, flagged: true },
        { txType: 'OFF_RAMP', fiatAmount: 180000, cryptoAmount: 0.92, cryptoCurrency: 'ETH', sourceAccount: 'HDFC-ACC-7891', destinationWallet: '0x3c1d...a82f', exchange: 'CoinDCX', riskScore: 72, flagged: true },
        { txType: 'TRANSFER', fiatAmount: 0, cryptoAmount: 3.2, cryptoCurrency: 'BTC', sourceAccount: '0x7a3b...f91e', destinationWallet: '0xbc4a...2d10', exchange: 'P2P', riskScore: 95, flagged: true },
        { txType: 'ON_RAMP', fiatAmount: 50000, cryptoAmount: 0.28, cryptoCurrency: 'ETH', sourceAccount: 'PNB-ACC-2201', destinationWallet: '0x91ff...c3b7', exchange: 'Binance', riskScore: 45, flagged: false },
        { txType: 'OFF_RAMP', fiatAmount: 420000, cryptoAmount: 2.1, cryptoCurrency: 'BTC', sourceAccount: 'AXIS-ACC-5567', destinationWallet: '0x44ea...710b', exchange: 'Unocoin', riskScore: 89, flagged: true },
        { txType: 'ON_RAMP', fiatAmount: 75000, cryptoAmount: 0.41, cryptoCurrency: 'ETH', sourceAccount: 'BOM-ACC-3340', destinationWallet: '0x55dc...e98a', exchange: 'ZebPay', riskScore: 63, flagged: false },
    ];
    for (const tx of cryptoTxs) {
        await trackCryptoTransaction(tx);
    }
}

export default {
    auditChain,
    blacklistChain,
    cryptoChain,
    recordAuditAction,
    verifyAuditChain,
    broadcastMuleAccount,
    checkBlacklistStatus,
    trackCryptoTransaction,
    getCryptoTransactions,
    getAllChainStats,
    seedDemoData,
    sha256,
};
