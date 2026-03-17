import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

export default function SonarRipple() {
    const [ripples, setRipples] = useState([]);

    useEffect(() => {
        const handleClick = (e) => {
            const newRipple = {
                id: Date.now(),
                x: e.clientX,
                y: e.clientY,
            };
            setRipples((prev) => [...prev, newRipple]);
        };

        window.addEventListener('click', handleClick);
        return () => window.removeEventListener('click', handleClick);
    }, []);

    const removeRipple = (id) => {
        setRipples((prev) => prev.filter((ripple) => ripple.id !== id));
    };

    return (
        <div className="fixed inset-0 pointer-events-none z-[99999] overflow-hidden">
            <AnimatePresence>
                {ripples.map((ripple) => (
                    <motion.div
                        key={ripple.id}
                        initial={{ opacity: 0.8, scale: 0 }}
                        animate={{ opacity: 0, scale: 4 }}
                        exit={{ opacity: 0 }}
                        transition={{ duration: 1.5, ease: "easeOut" }}
                        onAnimationComplete={() => removeRipple(ripple.id)}
                        className="absolute rounded-full border border-[#6FFAFF] shadow-[0_0_15px_#6FFAFF]"
                        style={{
                            left: ripple.x,
                            top: ripple.y,
                            width: '100px',
                            height: '100px',
                            marginLeft: '-50px',
                            marginTop: '-50px',
                        }}
                    />
                ))}
            </AnimatePresence>
        </div>
    );
}
