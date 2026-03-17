import { useRef, useEffect, useCallback } from 'react';

export const useAudioSystem = () => {
    const audioContext = useRef(null);
    const humOscillator = useRef(null);
    const humGain = useRef(null);

    // Initialize Audio Context (must be triggered by user interaction first usually, but we set it up)
    const initAudio = useCallback(() => {
        if (!audioContext.current) {
            audioContext.current = new (window.AudioContext || window.webkitAudioContext)();

            // Background Drone (Server Hum)
            // Create oscillator
            const osc = audioContext.current.createOscillator();
            const gain = audioContext.current.createGain();

            osc.type = 'sawtooth';
            osc.frequency.setValueAtTime(50, audioContext.current.currentTime); // Low hum

            // Filter to make it muddy/ambient
            const filter = audioContext.current.createBiquadFilter();
            filter.type = 'lowpass';
            filter.frequency.setValueAtTime(120, audioContext.current.currentTime);

            gain.gain.setValueAtTime(0.015, audioContext.current.currentTime); // Very quiet

            osc.connect(filter);
            filter.connect(gain);
            gain.connect(audioContext.current.destination);

            osc.start();
            humOscillator.current = osc;
            humGain.current = gain;
        } else if (audioContext.current.state === 'suspended') {
            audioContext.current.resume();
        }
    }, []);

    const playHover = useCallback(() => {
        if (!audioContext.current) return;
        const ctx = audioContext.current;

        const osc = ctx.createOscillator();
        const gain = ctx.createGain();

        osc.type = 'sine';
        osc.frequency.setValueAtTime(800, ctx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(1200, ctx.currentTime + 0.05);

        gain.gain.setValueAtTime(0.05, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.05);

        osc.connect(gain);
        gain.connect(ctx.destination);

        osc.start();
        osc.stop(ctx.currentTime + 0.05);
    }, []);

    const playClick = useCallback(() => {
        if (!audioContext.current) initAudio(); // Try to init if not ready
        if (!audioContext.current) return;

        const ctx = audioContext.current;
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();

        // High tech "lock" sound
        osc.type = 'square';
        osc.frequency.setValueAtTime(200, ctx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(50, ctx.currentTime + 0.1);

        gain.gain.setValueAtTime(0.05, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.1);

        osc.connect(gain);
        gain.connect(ctx.destination);

        osc.start();
        osc.stop(ctx.currentTime + 0.1);
    }, [initAudio]);

    const playSuccess = useCallback(() => {
        if (!audioContext.current) initAudio();
        if (!audioContext.current) return;

        const ctx = audioContext.current;
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();

        // Victory Harmonic
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(440, ctx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.3); // High pitch sweep

        gain.gain.setValueAtTime(0.1, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.6);

        osc.connect(gain);
        gain.connect(ctx.destination);

        osc.start();
        osc.stop(ctx.currentTime + 0.6);

        // Secondary chime
        const osc2 = ctx.createOscillator();
        const gain2 = ctx.createGain();
        osc2.type = 'sine';
        osc2.frequency.setValueAtTime(660, ctx.currentTime + 0.1);
        osc2.frequency.exponentialRampToValueAtTime(1320, ctx.currentTime + 0.4);

        gain2.gain.setValueAtTime(0.05, ctx.currentTime + 0.1);
        gain2.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.6);

        osc2.connect(gain2);
        gain2.connect(ctx.destination);
        osc2.start(ctx.currentTime + 0.1);
        osc2.stop(ctx.currentTime + 0.6);

    }, [initAudio]);

    return { initAudio, playHover, playClick, playSuccess };
};
