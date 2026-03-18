// Loading spinner component with Detectra theme
import React from 'react';
import { motion } from 'framer-motion';

interface LoadingSpinnerProps {
    message?: string;
}

export default function LoadingSpinner({ message = 'Loading...' }: LoadingSpinnerProps) {
    return (
        <div className="flex flex-col items-center justify-center gap-4">
            <motion.div
                className="w-16 h-16 border-4 border-[#6FFAFF]/20 border-t-[#6FFAFF] rounded-full"
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
            />
            <p className="text-[#6FFAFF] text-sm">{message}</p>
        </div>
    );
}
