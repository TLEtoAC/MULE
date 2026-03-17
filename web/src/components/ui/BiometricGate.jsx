import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ShieldAlert, ShieldCheck, Aperture, Activity } from 'lucide-react';
import { useAudioSystem } from '../../hooks/useAudioSystem';
import CustomCursor from './CustomCursor';

export default function BiometricGate({ onVerified }) {
    const [status, setStatus] = useState('idle'); // idle, scanning, success, error
    const [errorMsg, setErrorMsg] = useState('');
    const { initAudio, playClick, playHover, playSuccess } = useAudioSystem();

    const handleAuthenticate = async () => {
        initAudio();
        playClick();
        setStatus('scanning');
        setErrorMsg('');

        try {
            const available = await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable();

            const challenge = new Uint8Array(32);
            window.crypto.getRandomValues(challenge);

            await navigator.credentials.create({
                publicKey: {
                    challenge,
                    rp: { name: "Detectra Systems", id: window.location.hostname },
                    user: {
                        id: Uint8Array.from("ADMIN_ID", c => c.charCodeAt(0)),
                        name: "admin@detectra.gov",
                        displayName: "Authorized Personnel"
                    },
                    pubKeyCredParams: [{ alg: -7, type: "public-key" }],
                    authenticatorSelection: {
                        authenticatorAttachment: "platform",
                        userVerification: "required"
                    },
                    timeout: 60000,
                    attestation: "direct"
                }
            });

            setStatus('success');
            playSuccess();
            setTimeout(() => {
                onVerified();
            }, 2000);

        } catch (err) {
            console.error("Auth Failed:", err);
            setStatus('error');
            setErrorMsg('BIOMETRIC MISMATCH');
            setTimeout(() => setStatus('idle'), 3000);
        }
    };

    return (
        <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0, scale: 1.5, filter: 'blur(40px)' }}
            className="fixed inset-0 z-[100000] bg-black flex flex-col items-center justify-center font-[Rajdhani] select-none overflow-hidden cursor-none"
        >
            <CustomCursor />

            {/* --- BACKGROUND: ONLY D.png --- */}
            <div className="absolute inset-0 z-0 opacity-50">
                <img
                    src="/assets/D.png"
                    alt="Background"
                    className="w-full h-full object-cover opacity-40 animate-pulse-slow"
                />
                <div className="absolute inset-0 bg-black/60"></div>
            </div>

            <AnimatePresence mode='wait'>
                {status === 'idle' && (
                    <motion.div
                        key="idle"
                        initial={{ scale: 0.9, opacity: 0 }}
                        animate={{ scale: 1, opacity: 1 }}
                        exit={{ scale: 1.1, opacity: 0, filter: 'blur(10px)' }}
                        className="relative z-10 flex flex-col items-center gap-8"
                    >
                        {/* SIMPLE BOX CONTAINER (NO GLOW) */}
                        <div
                            className="relative group cursor-pointer"
                            onClick={handleAuthenticate}
                            onMouseEnter={playHover}
                        >
                            <div className="w-fit h-fit p-1 bg-white border border-[#6FFAFF]/40 flex items-center justify-center overflow-hidden transition-colors duration-300 group-hover:border-[#6FFAFF] relative shadow-[0_0_20px_rgba(255,255,255,0.2)]">

                                {/* Logo Inside Box */}
                                <img
                                    src="/assets/detectra-logo.png"
                                    className="w-40 h-40 object-contain mix-blend-multiply opacity-100 relative z-10"
                                    alt="Detectra Logo"
                                />

                                {/* Scanning Beam Animation */}
                                <motion.div
                                    className="absolute top-0 left-0 w-full h-[2px] bg-cyan-400/50 shadow-[0_0_10px_2px_rgba(6,182,212,0.5)] z-20"
                                    animate={{ top: ['0%', '100%', '0%'] }}
                                    transition={{ duration: 3, ease: "linear", repeat: Infinity }}
                                />

                                {/* Minimal Corner Text */}
                                <div className="absolute top-1 right-1 text-[8px] text-black/60 font-mono tracking-widest leading-none z-20">SEC-9</div>
                                <div className="absolute bottom-1 left-1 text-[8px] text-black/60 font-mono tracking-widest leading-none z-20">BIO-ID</div>
                            </div>
                        </div>

                        {/* TEXT BELOW BOX */}
                        <div className="text-center space-y-2">
                            <motion.h1
                                className="text-7xl text-white font-bold tracking-[0.1em] drop-shadow-[0_0_15px_rgba(255,255,255,0.8)]"
                                animate={{ opacity: [1, 0.8, 1, 0.9, 1] }}
                                transition={{ duration: 0.2, repeat: Infinity, repeatDelay: 3 }}
                            >
                                CLASSIFIED ACCESS
                            </motion.h1>
                            <motion.p
                                className="text-[#6FFAFF]/80 tracking-[0.5em] text-sm uppercase font-semibold"
                                animate={{ opacity: [0.5, 1, 0.5] }}
                                transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
                            >
                                Secure Biometric Verification Required
                            </motion.p>
                        </div>
                    </motion.div>
                )}

                {status === 'scanning' && (
                    <motion.div
                        key="scanning"
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        className="flex flex-col items-center gap-10 relative z-10"
                    >
                        {/* Scanning Animation */}
                        <div className="relative w-64 h-64 flex items-center justify-center">
                            <div className="absolute inset-0 border-t-4 border-[#6FFAFF] rounded-full animate-spin duration-500"></div>
                            <img
                                src="/assets/detectra-logo.png"
                                className="w-32 h-32 object-contain brightness-0 invert opacity-50 animate-pulse"
                                alt="Scanning"
                            />
                        </div>
                        <div className="text-center">
                            <h2 className="text-3xl text-white font-bold tracking-[0.2em]">ANALYZING...</h2>
                        </div>
                    </motion.div>
                )}

                {status === 'success' && (
                    <motion.div
                        key="success"
                        initial={{ scale: 0.8, opacity: 0 }}
                        animate={{ scale: 1, opacity: 1 }}
                        className="flex flex-col items-center gap-8 relative z-10"
                    >
                        <div className="relative w-64 h-64 flex items-center justify-center">
                            <Aperture size={100} className="text-[#6FFAFF] animate-spin-slow" />
                            <ShieldCheck size={60} className="absolute text-white" />
                        </div>
                        <h1 className="text-5xl text-white font-bold tracking-[0.1em]">IDENTITY CONFIRMED</h1>
                    </motion.div>
                )}

                {status === 'error' && (
                    <motion.div
                        key="error"
                        className="flex flex-col items-center gap-8 relative z-10"
                    >
                        <ShieldAlert size={100} className="text-red-600" />
                        <h1 className="text-4xl text-red-500 font-bold tracking-[0.2em]">ACCESS DENIED</h1>
                        <button onClick={() => setStatus('idle')} className="text-red-400 hover:text-white underline tracking-widest cursor-pointer">
                            RETRY
                        </button>
                    </motion.div>
                )}
            </AnimatePresence>

            {/* Footer */}
            <div className="fixed bottom-0 w-full p-8 flex justify-between items-end text-[#6FFAFF]/30 text-[10px] font-mono z-20 pointer-events-none">
                <span>SYS.STATUS: ONLINE</span>
                <span>DETECTRA.OS // V.4.0</span>
            </div>
        </motion.div>
    );
}

// Ensure Hexagon Clip works
const style = document.createElement('style');
style.innerHTML = `
  .hexagon-clip-path {
    clip-path: polygon(50% 0%, 100% 25%, 100% 75%, 50% 100%, 0% 75%, 0% 25%);
  }
`;
document.head.appendChild(style);
