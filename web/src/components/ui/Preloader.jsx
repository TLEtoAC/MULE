import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

const bootSequence = [
    { text: "INITIALIZING DETECTRA CORE...", delay: 0 },
    { text: "CONNECTING TO RBI SECURE NETWORK...", delay: 800 },
    { text: "LOADING NEURAL MODULES...", delay: 1600 },
    { text: "VERIFYING BIOMETRICS...", delay: 2200 },
    { text: "ACCESS GRANTED.", delay: 3000 },
];

export default function Preloader({ onComplete }) {
    const [currentLine, setCurrentLine] = useState(0);

    useEffect(() => {
        if (currentLine < bootSequence.length) {
            const timeout = setTimeout(() => {
                setCurrentLine(prev => prev + 1);
            }, bootSequence[currentLine].delay - (currentLine > 0 ? bootSequence[currentLine - 1].delay : 0));
            return () => clearTimeout(timeout);
        } else {
            const finishTimeout = setTimeout(() => {
                onComplete();
            }, 800);
            return () => clearTimeout(finishTimeout);
        }
    }, [currentLine, onComplete]);

    return (
        <motion.div
            className="fixed inset-0 z-[10000] bg-black flex flex-col items-center justify-center font-[Monospace] overflow-hidden"
            exit={{ opacity: 0, scale: 1.1, filter: 'blur(20px)' }}
            transition={{ duration: 0.8, ease: "easeInOut" }}
        >
            <div className="w-full max-w-lg px-6">
                <div className="flex flex-col gap-2">
                    {bootSequence.slice(0, currentLine + 1).map((line, index) => (
                        <motion.div
                            key={index}
                            initial={{ opacity: 0, x: -20 }}
                            animate={{ opacity: 1, x: 0 }}
                            className="text-[#6FFAFF] text-sm md:text-base tracking-widest"
                        >
                            <span className="opacity-50 mr-2">{`>`}</span>
                            {line.text}
                        </motion.div>
                    ))}
                    {currentLine < bootSequence.length && (
                        <motion.div
                            animate={{ opacity: [0, 1, 0] }}
                            transition={{ repeat: Infinity, duration: 0.5 }}
                            className="w-3 h-5 bg-[#6FFAFF] ml-4"
                        />
                    )}
                </div>

                {/* Progress Bar */}
                <div className="mt-8 w-full h-1 bg-[#6FFAFF]/20 rounded-full overflow-hidden">
                    <motion.div
                        className="h-full bg-[#6FFAFF]"
                        initial={{ width: "0%" }}
                        animate={{ width: "100%" }}
                        transition={{ duration: 3.5, ease: "easeInOut" }}
                    />
                </div>

                <p className="fixed bottom-8 text-[#6FFAFF]/40 text-[10px] tracking-[0.3em] font-[Inter]">
                    SYSTEM ID: 894-XJ-92
                </p>
            </div>
        </motion.div>
    );
}
