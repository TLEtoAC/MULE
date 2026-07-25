import React, { useEffect, useState } from 'react';
import { motion, useMotionValue, useSpring } from 'framer-motion';

export default function CustomCursor() {
    const [isHovering, setIsHovering] = useState(false);

    // Mouse position state
    const mouseX = useMotionValue(0);
    const mouseY = useMotionValue(0);

    // Smooth spring animation for the cursor
    const springConfig = { damping: 25, stiffness: 400 };
    const cursorX = useSpring(mouseX, springConfig);
    const cursorY = useSpring(mouseY, springConfig);

    useEffect(() => {
        const moveCursor = (e) => {
            mouseX.set(e.clientX - 16); // Center the cursor (32px / 2)
            mouseY.set(e.clientY - 16);
        };

        const handleMouseEnter = () => setIsHovering(true);
        const handleMouseLeave = () => setIsHovering(false);

        // Add event listeners
        window.addEventListener('mousemove', moveCursor);

        // Add hover effect for interactive elements
        const interactiveElements = document.querySelectorAll('a, button, input, textarea, select, [role="button"]');
        interactiveElements.forEach(el => {
            el.addEventListener('mouseenter', handleMouseEnter);
            el.addEventListener('mouseleave', handleMouseLeave);
        });

        // MutationObserver to handle dynamically added elements
        const observer = new MutationObserver((mutations) => {
            mutations.forEach((mutation) => {
                if (mutation.addedNodes.length) {
                    const newInteractiveElements = document.querySelectorAll('a, button, input, textarea, select, [role="button"]');
                    newInteractiveElements.forEach(el => {
                        el.addEventListener('mouseenter', handleMouseEnter);
                        el.addEventListener('mouseleave', handleMouseLeave);
                    });
                }
            });
        });

        observer.observe(document.body, { childList: true, subtree: true });

        return () => {
            window.removeEventListener('mousemove', moveCursor);
            interactiveElements.forEach(el => {
                el.removeEventListener('mouseenter', handleMouseEnter);
                el.removeEventListener('mouseleave', handleMouseLeave);
            });
            observer.disconnect();
        };
    }, [mouseX, mouseY]);

    return (
        <>
            {/* Main Dot Cursor */}
            <motion.div
                className="fixed top-0 left-0 w-1 h-1 bg-[#6FFAFF] pointer-events-none z-[99999] mix-blend-difference"
                style={{
                    x: mouseX,
                    y: mouseY,
                    translateX: 15.5, // Center in 32px box
                    translateY: 15.5
                }}
            />

            {/* Targeting Brackets Cursor */}
            <motion.div
                className="fixed top-0 left-0 w-8 h-8 pointer-events-none z-[99999] mix-blend-difference flex items-center justify-center p-1"
                style={{ x: cursorX, y: cursorY }}
                animate={{
                    scale: isHovering ? 1.5 : 1,
                    rotate: isHovering ? 45 : 0,
                }}
                transition={{ duration: 0.2 }}
            >
                {/* Top Left Corner */}
                <div className="absolute top-0 left-0 w-2 h-2 border-l-2 border-t-2 border-[#6FFAFF]"></div>
                {/* Top Right Corner */}
                <div className="absolute top-0 right-0 w-2 h-2 border-r-2 border-t-2 border-[#6FFAFF]"></div>
                {/* Bottom Left Corner */}
                <div className="absolute bottom-0 left-0 w-2 h-2 border-l-2 border-b-2 border-[#6FFAFF]"></div>
                {/* Bottom Right Corner */}
                <div className="absolute bottom-0 right-0 w-2 h-2 border-r-2 border-b-2 border-[#6FFAFF]"></div>
            </motion.div>
        </>
    );
}
