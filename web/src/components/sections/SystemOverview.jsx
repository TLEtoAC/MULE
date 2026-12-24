import React from 'react';
import { motion } from 'framer-motion';
import TiltCard from '../ui/TiltCard';

export default function SystemOverview({ ready }) {
    return (
        <section id="system" className="relative w-full bg-[#050505] min-h-screen flex flex-col items-center pt-0 -mt-[8vh] z-20" onMouseMove={(e) => {
            const cards = document.querySelectorAll('.tilt-card');
            cards.forEach(card => {
                const rect = card.getBoundingClientRect();
                const x = e.clientX - rect.left;
                const y = e.clientY - rect.top;
                card.style.setProperty('--mouse-x', `${x}px`);
                card.style.setProperty('--mouse-y', `${y}px`);
            });
        }}>

            {/* Global Visualization - Spotlight Effect */}
            <div
                className="relative w-full mb-0 flex justify-center overflow-hidden group"
                onMouseMove={(e) => {
                    const rect = e.currentTarget.getBoundingClientRect();
                    e.currentTarget.style.setProperty('--spotlight-x', `${e.clientX - rect.left}px`);
                    e.currentTarget.style.setProperty('--spotlight-y', `${e.clientY - rect.top}px`);
                }}
            >
                {/* Base Dark Map (Always Visible but Dim) */}
                <div className="relative w-full h-[600px] flex items-center justify-center opacity-30 blur-[2px] transition-all duration-500">
                    <img
                        src="/assets/global.png"
                        alt="Global Network"
                        className="w-full h-full object-cover mix-blend-screen"
                    />
                </div>

                {/* Spotlight Layer (Reveals fully lit map) */}
                <div
                    className="absolute inset-0 w-full h-[600px] flex items-center justify-center pointer-events-none"
                    style={{
                        maskImage: 'radial-gradient(circle 300px at var(--spotlight-x, 50%) var(--spotlight-y, 50%), black 10%, transparent 90%)',
                        WebkitMaskImage: 'radial-gradient(circle 300px at var(--spotlight-x, 50%) var(--spotlight-y, 50%), black 10%, transparent 90%)',
                    }}
                >
                    <img
                        src="/assets/global.png"
                        alt="Global Network Highlight"
                        className="w-full h-full object-cover mix-blend-screen drop-shadow-[0_0_20px_#6FFAFF]"
                    />
                    {/* Extra Glows in Spotlight */}
                    <div className="absolute top-1/2 left-1/2 w-4 h-4 bg-[#6FFAFF] rounded-full blur-[2px] animate-pulse"></div>
                </div>
            </div>

            {/* Core Intelligence Modules - Overlapping 20% */}
            <div className="w-full max-w-7xl mx-auto px-6 -mt-[20%] relative z-20">
                <motion.div
                    initial={{ opacity: 0, y: 50 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true }}
                    className="flex flex-col md:flex-row gap-6 justify-center items-stretch"
                >
                    <CoreCard
                        title="Central Intelligence Core"
                        subtitle="The RBI brain overseeing all banks"
                        image="/assets/cia.png"
                        page="overview"
                        delay={0.2}
                    />
                    <CoreCard
                        title="Bank Intelligence Layer"
                        subtitle="Advanced analytics for all connected banks"
                        image="/assets/bank.png"
                        page="aml"
                        delay={0.4}
                    />
                    <CoreCard
                        title="Mule Network Graph"
                        subtitle="Visualizing suspicious transaction patterns"
                        image="/assets/network.png"
                        page={ready ? 'network' : 'analysis'}
                        delay={0.6}
                    />
                </motion.div>
            </div>

            <footer className="w-full py-10 text-center">
                <p className="text-[10px] text-[#6FFAFF]/40 font-[Inter] uppercase tracking-[0.3em]">
                    DETECTRA – The Intelligence Layer of India's Financial System
                </p>
            </footer>
        </section>
    );
}

function CoreCard({ title, subtitle, image, page, delay }) {
    return (
        <motion.div
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.8, delay: delay }}
            className="flex-1 min-w-[300px]"
        >
            <TiltCard className="group relative h-full bg-black/40 border border-white/10 rounded-2xl overflow-hidden hover:border-[#6FFAFF]/40 transition-all duration-500 hover:shadow-[0_0_30px_rgba(111,250,255,0.05)]">
                {/* Image Container */}
                <div className="relative h-64 w-full overflow-hidden bg-black/50">
                    <div className="absolute inset-0 bg-gradient-to-t from-black via-transparent to-transparent z-10"></div>
                    <img
                        src={image}
                        alt={title}
                        className="w-full h-full object-cover transform group-hover:scale-105 transition-transform duration-700 opacity-80 group-hover:opacity-100"
                    />
                </div>

                {/* Content */}
                <div className="relative z-20 p-6 flex flex-col items-center text-center flex-grow bg-[#050505] border-t border-white/5">
                    <h3 className="text-3xl font-[Inter] font-semibold text-white tracking-wide mb-3 group-hover:text-[#6FFAFF] transition-colors">
                        {title}
                    </h3>
                    <p className="text-lg text-gray-500 font-[Inter] mb-8 max-w-[280px]">
                        {subtitle}
                    </p>
                    <button aria-label={`Explore ${title}`} onClick={() => { window.location.hash = page; }} className="group relative px-8 py-3 bg-[#6FFAFF]/5 backdrop-blur-xl border border-[#6FFAFF]/30 text-[#6FFAFF] font-bold uppercase tracking-[0.2em] hover:bg-[#6FFAFF] hover:text-black transition-all duration-300 rounded-sm overflow-hidden min-w-[180px]">
                        <span className="relative z-10">Explore</span>
                        <div className="absolute inset-0 bg-[#6FFAFF] transform scale-x-0 group-hover:scale-x-100 transition-transform origin-left duration-300 z-0"></div>
                    </button>
                </div>
            </TiltCard>
        </motion.div>
    );
}
