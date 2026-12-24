import React, { useRef, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Scan, Eye, Activity, Globe, Zap } from 'lucide-react';

// VideoController for Single Play then Freeze
function VideoController() {
    const videoRef = useRef(null);

    const handleTimeUpdate = () => {
        if (videoRef.current && videoRef.current.currentTime >= 8.0) {
            videoRef.current.pause();
        }
    };

    return (
        <video
            ref={videoRef}
            autoPlay
            playsInline
            onTimeUpdate={handleTimeUpdate}
            className="w-full h-full object-cover"
        >
            <source src="/assets/hero-video.mp4" type="video/mp4" />
        </video>
    );
}

export default function Hero() {
    return (
        <section className="relative w-full h-screen flex flex-col justify-end overflow-hidden">
            {/* Video Background - Shifted Down for Navbar Visibility */}
            <div className="absolute top-24 bottom-0 left-0 right-0 z-0 bg-[#050505]">
                <VideoController />
                {/* Cinematic Gradient Overlays */}
                <div className="absolute top-0 left-0 w-full h-64 bg-gradient-to-b from-black/80 to-transparent z-10"></div>
                {/* Reduced bottom fade height to match lower content */}
                <div className="absolute bottom-0 left-0 w-full h-[50vh] bg-gradient-to-t from-[#050505] via-[#050505]/70 to-transparent"></div>
            </div>

            {/* Main Content Container - Anchored Absolute Bottom */}
            {/* Main Content Container - Anchored Absolute Bottom */}
            <div className="relative z-10 w-full max-w-[1400px] mx-auto px-6 pb-[20vh] flex flex-col items-center text-center justify-end h-full">

                {/* Text Content */}
                <motion.div
                    initial={{ opacity: 0, scale: 0.9 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ duration: 1.5, ease: 'easeOut' }}
                    className="relative z-10"
                >
                    <motion.div
                        initial={{ opacity: 0, y: 30 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 1.5, delay: 4, ease: 'easeOut' }}
                        className="mb-8 space-y-6"
                    >
                        <div className="relative group cursor-default">
                            {/* Main Title */}
                            <h1
                                className="relative z-10 text-6xl md:text-[9rem] font-bold tracking-tight text-white font-[Rajdhani] leading-[0.8] mb-4 mix-blend-difference group-hover:opacity-80 transition-opacity duration-100"
                                style={{ textShadow: '0 0 20px rgba(111, 250, 255, 0.6), 0 0 40px rgba(111, 250, 255, 0.4)' }}
                            >
                                DETECTRA
                            </h1>

                            {/* Electric Current Effect */}
                            <h1
                                className="absolute top-0 left-0 z-20 text-6xl md:text-[9rem] font-bold tracking-tight text-[#6FFAFF] font-[Rajdhani] leading-[0.8] opacity-0 group-hover:opacity-100 mix-blend-screen pointer-events-none"
                                style={{
                                    textShadow: '0 0 10px #6FFAFF, 0 0 30px #6FFAFF, 0 0 60px white',
                                    filter: 'blur(1px)'
                                }}
                            >
                                <motion.span
                                    animate={{ opacity: [0, 1, 0, 1, 0] }}
                                    transition={{ duration: 0.1, repeat: Infinity, repeatDelay: 0.05 }}
                                >
                                    DETECTRA
                                </motion.span>
                            </h1>

                            {/* Sparks/Arcs */}
                            <div className="absolute inset-0 opacity-0 group-hover:opacity-100 pointer-events-none">
                                <motion.div
                                    className="absolute top-1/2 left-[10%] w-[80%] h-[2px] bg-white shadow-[0_0_10px_#6FFAFF]"
                                    animate={{ opacity: [0, 1, 0], scaleY: [1, 2, 1], rotate: [0, 1, -1, 0] }}
                                    transition={{ duration: 0.2, repeat: Infinity, repeatDelay: 0.3 }}
                                />
                            </div>
                        </div>

                        {/* Subtitles */}
                        <div className="flex flex-col items-center justify-center gap-2 opacity-90 mb-2">
                            <p className="text-xl md:text-2xl text-white font-[Rajdhani] tracking-[0.1em] font-light">
                                AI Mule Detection Network
                            </p>
                            <p className="text-2xl md:text-4xl text-gray-300 font-[Rajdhani] tracking-[0.05em] font-medium mt-2">
                                The Brain of Financial Security
                            </p>
                        </div>
                    </motion.div>

                    {/* Action Buttons - Larger */}
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 1, delay: 0.3 }}
                        className="flex flex-col md:flex-row items-center justify-center gap-8 mb-1 scale-100 origin-bottom mt-10"
                    >
                        <button onClick={() => { window.location.hash = 'analysis'; }} className="group relative px-10 py-4 bg-[#6FFAFF]/5 backdrop-blur-xl border border-[#6FFAFF]/30 text-[#6FFAFF] font-bold uppercase tracking-[0.25em] hover:bg-[#6FFAFF] hover:text-black transition-all duration-300 rounded-sm overflow-hidden min-w-[240px]">
                            <span className="relative z-10 flex items-center justify-center gap-3 text-sm drop-shadow-[0_0_8px_rgba(111,250,255,0.8)]">
                                <Scan size={16} /> Scan Transaction
                            </span>
                            <div className="absolute inset-0 bg-[#6FFAFF] transform scale-x-0 group-hover:scale-x-100 transition-transform origin-left duration-300 z-0"></div>
                        </button>

                        <button onClick={() => document.getElementById('system')?.scrollIntoView({ behavior: 'smooth' })} className="group px-10 py-4 bg-black/40 backdrop-blur-xl border border-white/10 text-white font-bold uppercase tracking-[0.25em] hover:bg-white/10 hover:border-white/30 transition-all duration-300 rounded-sm min-w-[240px] flex items-center justify-center gap-3 text-sm">
                            <Eye size={16} /> View System
                        </button>
                    </motion.div>
                </motion.div>
            </div>

            {/* Scroll Indicator - Premium Glassmorphic - Moved to independent absolute bottom */}
            <motion.div
                initial={{ opacity: 0, y: -20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 2.5, duration: 1 }}
                className="absolute bottom-12 left-1/2 transform -translate-x-1/2 flex flex-col items-center gap-3 z-50 pointer-events-none"
            >
                <div className="relative group">
                    {/* Inner Glow */}
                    <div className="absolute inset-0 bg-[#6FFAFF] blur-xl opacity-20 group-hover:opacity-40 transition-opacity duration-500 rounded-full"></div>

                    <div className="relative w-[36px] h-[64px] rounded-full bg-black/40 backdrop-blur-md border border-white/10 shadow-[0_0_20px_rgba(111,250,255,0.15)] flex justify-center p-2 box-border group-hover:border-[#6FFAFF]/40 transition-colors duration-300">
                        <motion.div
                            animate={{
                                y: [0, 28, 0],
                                opacity: [1, 0, 0], // Refined fade out
                            }}
                            transition={{
                                duration: 2,
                                repeat: Infinity,
                                ease: "easeInOut",
                            }}
                            className="w-1.5 h-2.5 bg-gradient-to-b from-[#6FFAFF] to-transparent rounded-full shadow-[0_0_10px_#6FFAFF]"
                        />
                    </div>
                </div>

                <motion.span
                    animate={{ opacity: [0.4, 1, 0.4] }}
                    transition={{ duration: 3, repeat: Infinity }}
                    className="text-[9px] text-[#6FFAFF] uppercase tracking-[0.4em] font-[Rajdhani] font-medium drop-shadow-[0_0_5px_rgba(111,250,255,0.5)]"
                >
                    Scroll to Access
                </motion.span>
            </motion.div>
        </section>
    );
}

function FeatureCard({ title, subtitle, icon }) {
    return (
        <div className="group relative p-3 bg-[#0a0a0a]/80 backdrop-blur-2xl border border-white/5 hover:border-[#6FFAFF]/40 transition-all duration-500 rounded-lg text-left overflow-hidden h-[90px] flex flex-row items-center gap-4 hover:shadow-[0_0_20px_rgba(0,0,0,0.5)]">
            {/* Dynamic Glow */}
            <div className="absolute top-0 right-0 w-[100px] h-[100px] bg-gradient-to-br from-[#6FFAFF]/10 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-700 blur-2xl pointer-events-none"></div>

            <div className="relative z-10 shrink-0">
                <div className="w-10 h-10 rounded-full bg-white/5 flex items-center justify-center border border-white/10 group-hover:scale-110 group-hover:bg-[#6FFAFF]/10 group-hover:border-[#6FFAFF]/30 transition-all duration-500">
                    {icon}
                </div>
            </div>

            <div className="relative z-10 flex flex-col justify-center w-full">
                <h3 className="text-base font-[Rajdhani] font-bold text-white group-hover:text-[#6FFAFF] transition-colors leading-none tracking-wide mb-1">{title}</h3>

                <div className="flex justify-between items-center w-full pr-2">
                    <p className="text-[10px] text-gray-400 font-[Inter] leading-none uppercase tracking-wide">{subtitle}</p>
                    <span className="text-[#6FFAFF] text-xs transform translate-x-[-5px] opacity-0 group-hover:translate-x-0 group-hover:opacity-100 transition-all duration-300">→</span>
                </div>
            </div>
        </div>
    )
}
