import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Bot, X, Mic, Send, Volume2, VolumeX, Maximize2, Minimize2 } from 'lucide-react';
import { ai } from '../../lib/api';

export default function GlobalChatbot() {
    const [isOpen, setIsOpen] = useState(false);
    const [isExpanded, setIsExpanded] = useState(false);
    const [messages, setMessages] = useState([
        { role: 'assistant', content: 'DETECTRA Global AI Core Online. How may I assist you with your forensic investigations today?' }
    ]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    
    // Voice / Audio state
    const [isListening, setIsListening] = useState(false);
    const [voiceEnabled, setVoiceEnabled] = useState(true);
    const [availableVoices, setAvailableVoices] = useState([]);

    const messagesEndRef = useRef(null);
    const recognitionRef = useRef(null);
    const synthRef = useRef(window.speechSynthesis);

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages, isOpen]);

    useEffect(() => {
        // Init Speech Recognition
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (SpeechRecognition) {
            recognitionRef.current = new SpeechRecognition();
            recognitionRef.current.continuous = false;
            recognitionRef.current.interimResults = false;
            recognitionRef.current.lang = 'en-US';

            recognitionRef.current.onresult = (event) => {
                const transcript = event.results[0][0].transcript;
                setInput(transcript);
                handleSend(transcript);
            };

            recognitionRef.current.onend = () => {
                setIsListening(false);
            };
        }

        // Init Voices
        const loadVoices = () => {
            const voices = synthRef.current.getVoices();
            setAvailableVoices(voices);
        };
        loadVoices();
        if (speechSynthesis.onvoiceschanged !== undefined) {
            speechSynthesis.onvoiceschanged = loadVoices;
        }

        return () => {
            if (recognitionRef.current) recognitionRef.current.stop();
            synthRef.current.cancel();
        };
    }, []);

    const toggleListen = () => {
        if (!recognitionRef.current) return alert("Speech recognition is not supported in this browser.");
        
        if (isListening) {
            recognitionRef.current.stop();
            setIsListening(false);
        } else {
            recognitionRef.current.start();
            setIsListening(true);
        }
    };

    const speakText = (text) => {
        if (!voiceEnabled || !text) return;
        
        // Stop any current speech
        synthRef.current.cancel();
        
        const utterance = new SpeechSynthesisUtterance(text);
        
        // Try to find a good robotic or clear female/male voice (e.g. Google UK English Female, or similar)
        const preferredVoice = availableVoices.find(v => v.name.includes('Google') || v.name.includes('Samantha') || v.name.includes('English'));
        if (preferredVoice) utterance.voice = preferredVoice;
        
        utterance.rate = 1.05; // Slightly faster for AI feel
        utterance.pitch = 0.9;
        
        synthRef.current.speak(utterance);
    };

    const handleSend = async (textToSend) => {
        const query = typeof textToSend === 'string' ? textToSend : input;
        if (!query.trim()) return;

        const newMessages = [...messages, { role: 'user', content: query }];
        setMessages(newMessages);
        setInput('');
        setIsLoading(true);

        const queryLower = query.toLowerCase();
        let navigationTarget = null;
        let navigationName = "";

        if (queryLower.includes('open') || queryLower.includes('navigate') || queryLower.includes('go to') || queryLower.includes('show')) {
            if (queryLower.includes('bank')) {
                navigationTarget = 'banks';
                navigationName = 'Banks Section';
            } else if (queryLower.includes('user') || queryLower.includes('verification') || queryLower.includes('enforcement')) {
                navigationTarget = 'user'; // App.jsx supports 'user' routing to VerificationPortal
                navigationName = 'User / Verification Portal';
            } else if (queryLower.includes('rbi')) {
                navigationTarget = 'rbi';
                navigationName = 'RBI Brain';
            } else if (queryLower.includes('sar')) {
                navigationTarget = 'sar';
                navigationName = 'SAR Engine';
            } else if (queryLower.includes('analysis') || queryLower.includes('transaction')) {
                navigationTarget = 'analysis';
                navigationName = 'Transaction Analysis';
            } else if (queryLower.includes('spiral')) {
                navigationTarget = 'spiral';
                navigationName = 'Spiral Tracker';
            } else if (queryLower.includes('sankey') || queryLower.includes('network')) {
                navigationTarget = 'sankey';
                navigationName = 'Network / Sankey Diagram';
            } else if (queryLower.includes('audit')) {
                navigationTarget = 'audit';
                navigationName = 'Audit Trail';
            } else if (queryLower.includes('blockchain') || queryLower.includes('chain') || queryLower.includes('crypto') || queryLower.includes('blacklist')) {
                navigationTarget = 'blockchain';
                navigationName = 'Blockchain Integrity Dashboard';
            } else if (queryLower.includes('about')) {
                navigationTarget = 'about';
                navigationName = 'About Section';
            } else if (queryLower.includes('home') || queryLower.includes('dashboard')) {
                navigationTarget = 'home';
                navigationName = 'Main Dashboard';
            }
        }

        if (navigationTarget) {
            window.location.hash = navigationTarget;
            const msg = `Navigating to ${navigationName}.`;
            setMessages(prev => [...prev, { role: 'assistant', content: msg }]);
            if (voiceEnabled) {
                speakText(msg);
            }
            setIsLoading(false);
            return;
        }

        // Include a system prompt instruction to keep answers conversational and concise for voice if voice is enabled
        const payload = voiceEnabled 
            ? [{ role: 'system', content: 'You are the DETECTRA global AI assistant. The user is currently speaking with you via voice TTS. Keep your answers extremely concise (2-3 sentences max) and conversational.' }, ...newMessages]
            : newMessages;

        try {
            const res = await ai.chat(payload);
            setMessages(prev => [...prev, { role: 'assistant', content: res.answer }]);
            if (voiceEnabled) {
                speakText(res.answer);
            }
        } catch (error) {
            setMessages(prev => [...prev, { role: 'assistant', content: 'Error communicating with Groq Neural Core.' }]);
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <>
            {/* Floating Action Button */}
            <AnimatePresence>
                {!isOpen && (
                    <motion.button
                        initial={{ scale: 0, opacity: 0 }}
                        animate={{ scale: 1, opacity: 1 }}
                        exit={{ scale: 0, opacity: 0 }}
                        onClick={() => setIsOpen(true)}
                        className="fixed bottom-6 right-6 w-14 h-14 rounded-full bg-gradient-to-r from-[#DFBA73] to-[#C59B27] flex items-center justify-center shadow-[0_0_25px_rgba(223,186,115,0.4)] z-[9999] hover:scale-110 transition-transform group"
                    >
                        <Bot size={28} className="text-black group-hover:animate-pulse" />
                        
                        {/* Ping indicators */}
                        <div className="absolute inset-0 rounded-full border border-[#DFBA73] animate-ping opacity-30" />
                        <div className="absolute -top-1 -right-1 w-3 h-3 rounded-full bg-red-500 animate-pulse border border-black" />
                    </motion.button>
                )}
            </AnimatePresence>

            {/* Chatbot Interface */}
            <AnimatePresence>
                {isOpen && (
                    <motion.div
                        initial={{ opacity: 0, y: 20, scale: 0.95 }}
                        animate={{ 
                            opacity: 1, 
                            y: 0, 
                            scale: 1,
                            width: isExpanded ? '600px' : '380px',
                            height: isExpanded ? '80vh' : '600px'
                        }}
                        exit={{ opacity: 0, y: 20, scale: 0.95 }}
                        transition={{ type: 'spring', damping: 25, stiffness: 300 }}
                        className="fixed bottom-6 right-6 z-[9999] bg-gradient-to-b from-[#111] to-[#000] border border-[#DFBA73]/30 rounded-2xl shadow-[0_10px_40px_rgba(0,0,0,0.8),0_0_20px_rgba(223,186,115,0.15)] flex flex-col overflow-hidden origin-bottom-right"
                    >
                        {/* Header */}
                        <div className="px-4 py-3 bg-[#DFBA73]/10 border-b border-[#DFBA73]/20 flex justify-between items-center cursor-move">
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 rounded-full bg-[#DFBA73]/20 flex items-center justify-center border border-[#DFBA73]/40 relative">
                                    <Bot size={16} className="text-[#DFBA73]" />
                                    {isListening && (
                                        <div className="absolute inset-0 rounded-full bg-red-500/20 animate-ping" />
                                    )}
                                </div>
                                <div>
                                    <h3 className="text-sm font-[Rajdhani] font-bold text-[#DFBA73] uppercase tracking-wider leading-none">DETECTRA CORE</h3>
                                    <p className="text-[9px] text-gray-400 font-mono tracking-widest mt-0.5">Global Sentinel AI</p>
                                </div>
                            </div>
                            
                            <div className="flex items-center gap-2">
                                <button 
                                    onClick={() => {
                                        setVoiceEnabled(!voiceEnabled);
                                        if (voiceEnabled) synthRef.current.cancel();
                                    }}
                                    className={`p-1.5 rounded-lg transition-colors ${voiceEnabled ? 'bg-[#DFBA73]/20 text-[#DFBA73]' : 'text-gray-500 hover:bg-white/5'}`}
                                    title="Toggle Voice (TTS)"
                                >
                                    {voiceEnabled ? <Volume2 size={14} /> : <VolumeX size={14} />}
                                </button>
                                <button 
                                    onClick={() => setIsExpanded(!isExpanded)}
                                    className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-white/5 transition-colors"
                                >
                                    {isExpanded ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
                                </button>
                                <button 
                                    onClick={() => setIsOpen(false)}
                                    className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-white/5 transition-colors"
                                >
                                    <X size={16} />
                                </button>
                            </div>
                        </div>

                        {/* Messages Area */}
                        <div className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-thin scrollbar-thumb-[#DFBA73]/20">
                            {messages.map((msg, i) => (
                                <motion.div 
                                    initial={{ opacity: 0, x: msg.role === 'user' ? 10 : -10 }}
                                    animate={{ opacity: 1, x: 0 }}
                                    key={i} 
                                    className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                                >
                                    <div className={`max-w-[85%] rounded-xl p-3 text-xs leading-relaxed ${
                                        msg.role === 'user' 
                                            ? 'bg-gradient-to-br from-[#DFBA73] to-[#C59B27] text-black font-medium shadow-[0_4px_15px_rgba(223,186,115,0.2)] rounded-br-sm' 
                                            : 'bg-black/60 border border-[#DFBA73]/20 text-gray-300 rounded-bl-sm font-sans'
                                    }`}>
                                        <div className="whitespace-pre-wrap">{msg.content}</div>
                                    </div>
                                </motion.div>
                            ))}
                            {isLoading && (
                                <div className="flex justify-start">
                                    <div className="bg-black/60 border border-[#DFBA73]/20 rounded-xl rounded-bl-sm p-3 flex gap-1 items-center">
                                        <div className="w-1.5 h-1.5 rounded-full bg-[#DFBA73] animate-bounce" />
                                        <div className="w-1.5 h-1.5 rounded-full bg-[#DFBA73] animate-bounce delay-100" />
                                        <div className="w-1.5 h-1.5 rounded-full bg-[#DFBA73] animate-bounce delay-200" />
                                    </div>
                                </div>
                            )}
                            <div ref={messagesEndRef} />
                        </div>

                        {/* Input Area */}
                        <div className="p-3 bg-black/80 border-t border-[#DFBA73]/20">
                            <form 
                                onSubmit={(e) => { e.preventDefault(); handleSend(); }}
                                className="flex items-end gap-2 bg-[#1A140A] border border-[#DFBA73]/20 rounded-xl p-1 focus-within:border-[#DFBA73]/50 transition-colors"
                            >
                                <textarea
                                    value={input}
                                    onChange={(e) => setInput(e.target.value)}
                                    placeholder={isListening ? "Listening..." : "Ask DETECTRA anything..."}
                                    className="flex-1 bg-transparent text-white text-xs px-3 py-2.5 outline-none resize-none min-h-[40px] max-h-[120px] scrollbar-thin"
                                    rows={1}
                                    onKeyDown={(e) => {
                                        if (e.key === 'Enter' && !e.shiftKey) {
                                            e.preventDefault();
                                            handleSend();
                                        }
                                    }}
                                />
                                <div className="flex gap-1 pb-1 pr-1">
                                    <button 
                                        type="button"
                                        onClick={toggleListen}
                                        className={`p-2 rounded-lg transition-colors ${
                                            isListening 
                                                ? 'bg-red-500/20 text-red-500 animate-pulse' 
                                                : 'bg-black/40 text-gray-400 hover:text-[#DFBA73] hover:bg-[#DFBA73]/10'
                                        }`}
                                    >
                                        <Mic size={16} />
                                    </button>
                                    <button 
                                        type="submit"
                                        disabled={!input.trim() && !isListening}
                                        className="p-2 bg-[#DFBA73] text-black rounded-lg hover:bg-[#F5E2B3] disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                                    >
                                        <Send size={16} />
                                    </button>
                                </div>
                            </form>
                            <div className="text-center mt-2">
                                <span className="text-[8px] text-gray-500 uppercase tracking-widest">Powered by Groq Neural Core</span>
                            </div>
                        </div>
                    </motion.div>
                )}
            </AnimatePresence>
        </>
    );
}
