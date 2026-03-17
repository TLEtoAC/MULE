import React, { useRef } from 'react';
import { motion, useMotionValue, useSpring, useTransform } from 'framer-motion';

export default function TiltCard({ children, className = "" }) {
    const ref = useRef(null);

    // Mouse position values
    const x = useMotionValue(0);
    const y = useMotionValue(0);

    // Spring physics for smooth tilt
    const mouseXSpring = useSpring(x);
    const mouseYSpring = useSpring(y);

    // Transform mouse position to rotation degrees
    const rotateX = useTransform(mouseYSpring, [-0.5, 0.5], ["15deg", "-15deg"]);
    const rotateY = useTransform(mouseXSpring, [-0.5, 0.5], ["-15deg", "15deg"]);

    // Calculate mouse position relative to card center
    const handleMouseMove = (e) => {
        const rect = ref.current.getBoundingClientRect();

        const width = rect.width;
        const height = rect.height;

        const mouseX = e.clientX - rect.left;
        const mouseY = e.clientY - rect.top;

        // Calculate pct -0.5 to 0.5
        const xPct = mouseX / width - 0.5;
        const yPct = mouseY / height - 0.5;

        x.set(xPct);
        y.set(yPct);
    };

    const handleMouseLeave = () => {
        x.set(0);
        y.set(0);
    };

    return (
        <motion.div
            ref={ref}
            onMouseMove={handleMouseMove}
            onMouseLeave={handleMouseLeave}
            style={{
                rotateX,
                rotateY,
                transformStyle: "preserve-3d",
            }}
            className={className}
        >
            <div style={{ transform: "translateZ(50px)" }}>
                {children}
            </div>

            {/* Holographic Glare */}
            <motion.div
                className="absolute inset-0 z-10 opacity-0 group-hover:opacity-40 transition-opacity duration-500 rounded-2xl pointer-events-none"
                style={{
                    background: useTransform(
                        mouseXSpring,
                        [-0.5, 0.5],
                        ["radial-gradient(circle at 0% 0%, rgba(255,255,255,0.2) 0%, transparent 60%)", "radial-gradient(circle at 100% 100%, rgba(255,255,255,0.2) 0%, transparent 60%)"]
                    )
                }}
            />
        </motion.div>
    );
}
