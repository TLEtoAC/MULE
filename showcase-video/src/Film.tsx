import React from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  OffthreadVideo,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timeline from "./timeline.json";
import raj500 from "./fonts/rajdhani-500.woff2";
import raj600 from "./fonts/rajdhani-600.woff2";
import raj700 from "./fonts/rajdhani-700.woff2";
import inter400 from "./fonts/inter-400.woff2";
import inter500 from "./fonts/inter-500.woff2";

type Segment = { id: string; start: number; end: number; tail: number };
type Cue = { start: number; end: number; text: string };

const SEGMENTS = timeline.segments as Segment[];
const CUES = timeline.cues as Cue[];

const CHAPTER: Record<string, [string, string]> = {
  hook: ["01", "The pattern"],
  problem: ["02", "The blind spot"],
  intro: ["03", "Detectra"],
  solution: ["04", "The pipeline"],
  architecture: ["05", "How it runs"],
  demo: ["06", "Live graph"],
  spiral: ["07", "Network verdict"],
  sar: ["08", "The report"],
  metrics: ["09", "Evaluation"],
  modules: ["10", "The console"],
  close: ["11", "Detectra"],
};

const WINDOWS = SEGMENTS.map((s, i) => ({
  ...s,
  winStart: i === 0 ? 0 : s.start - 0.28,
  winEnd: i === SEGMENTS.length - 1 ? timeline.durationSec : SEGMENTS[i + 1].start - 0.28,
}));

const clamp = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

const easeOut = {
  ...clamp,
  easing: Easing.bezier(0.16, 1, 0.3, 1),
};

const PARTICLES = Array.from({ length: 42 }, (_, i) => ({
  x: (i * 79) % 100,
  y: (i * 47) % 100,
  r: 1.1 + (i % 4) * 0.55,
  drift: 12 + (i % 6) * 6,
}));

const NODES = [
  { x: 160, y: 700, mule: false },
  { x: 420, y: 560, mule: true },
  { x: 700, y: 740, mule: true },
  { x: 980, y: 600, mule: false },
  { x: 1240, y: 730, mule: true },
  { x: 1500, y: 580, mule: true },
  { x: 1760, y: 750, mule: false },
];

export const Film: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  return (
    <AbsoluteFill style={{ background: "#04070b", fontFamily: "Inter, sans-serif", overflow: "hidden" }}>
      <Fonts />
      <Backdrop t={t} />
      {WINDOWS.map((w) => (
        <Scene key={w.id} winStart={w.winStart} winEnd={w.winEnd}>
          {w.id === "hook" && <Hook local={(t - w.winStart)} />}
          {w.id === "problem" && <Problem local={t - w.winStart} />}
          {w.id === "intro" && <Intro local={t - w.winStart} />}
          {w.id === "solution" && <Solution local={t - w.winStart} />}
          {w.id === "architecture" && <Architecture local={t - w.winStart} />}
          {w.id === "demo" && <Demo local={t - w.winStart} dur={w.winEnd - w.winStart} />}
          {w.id === "spiral" && <Spiral local={t - w.winStart} />}
          {w.id === "sar" && <Sar local={t - w.winStart} />}
          {w.id === "metrics" && <Metrics local={t - w.winStart} />}
          {w.id === "modules" && <Modules local={t - w.winStart} />}
          {w.id === "close" && <Close local={t - w.winStart} />}
        </Scene>
      ))}
      <Chrome t={t} />
      <Subtitles t={t} />
      <Audio src={staticFile("audio/master.mp3")} />
    </AbsoluteFill>
  );
};

const Fonts: React.FC = () => (
  <style>
    {`
      @font-face { font-family: Rajdhani; src: url('${raj500}') format('woff2'); font-weight: 500; font-display: block; }
      @font-face { font-family: Rajdhani; src: url('${raj600}') format('woff2'); font-weight: 600; font-display: block; }
      @font-face { font-family: Rajdhani; src: url('${raj700}') format('woff2'); font-weight: 700; font-display: block; }
      @font-face { font-family: Inter; src: url('${inter400}') format('woff2'); font-weight: 400; font-display: block; }
      @font-face { font-family: Inter; src: url('${inter500}') format('woff2'); font-weight: 500; font-display: block; }
    `}
  </style>
);

const Backdrop: React.FC<{ t: number }> = ({ t }) => {
  const glowX = 30 + Math.sin(t * 0.35) * 18;
  const glowY = 40 + Math.cos(t * 0.22) * 10;
  return (
    <AbsoluteFill>
      <AbsoluteFill
        style={{
          background: `radial-gradient(900px 520px at ${glowX}% ${glowY}%, rgba(111,250,255,0.13), transparent 60%),
            radial-gradient(700px 480px at 80% 80%, rgba(80,40,120,0.18), transparent 55%),
            linear-gradient(180deg, #071016 0%, #04070b 45%, #070b10 100%)`,
        }}
      />
      <AbsoluteFill
        style={{
          opacity: 0.35,
          backgroundImage:
            "linear-gradient(rgba(111,250,255,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(111,250,255,0.05) 1px, transparent 1px)",
          backgroundSize: "80px 80px",
          transform: `translateY(${(t * 12) % 80}px)`,
        }}
      />
      {PARTICLES.map((p, i) => {
        const y = (p.y + t * (4 + (i % 5)) ) % 110;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: `${p.x}%`,
              top: `${y}%`,
              width: p.r * 2,
              height: p.r * 2,
              borderRadius: 99,
              background: i % 7 === 0 ? "#E4C56A" : "#6FFAFF",
              opacity: 0.25 + (i % 5) * 0.08,
              boxShadow: "0 0 10px rgba(111,250,255,0.7)",
            }}
          />
        );
      })}
      <AbsoluteFill
        style={{
          background: "radial-gradient(circle at center, transparent 40%, rgba(0,0,0,0.55) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

const Scene: React.FC<{ winStart: number; winEnd: number; children: React.ReactNode }> = ({
  winStart,
  winEnd,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  if (t < winStart - 0.05 || t > winEnd + 0.05) return null;
  const fade = 0.38;
  const opacity = interpolate(t, [winStart, winStart + fade, winEnd - fade, winEnd], [0, 1, 1, 0], clamp);
  const y = interpolate(t, [winStart, winStart + 0.7], [28, 0], easeOut);
  return (
    <AbsoluteFill style={{ opacity, transform: `translateY(${y}px)` }}>
      {children}
    </AbsoluteFill>
  );
};

const Kicker: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 18 }}>
    <div style={{ width: 36, height: 2, background: "#6FFAFF" }} />
    <div style={{ color: "rgba(111,250,255,0.8)", letterSpacing: "0.42em", fontSize: 14, fontWeight: 500, textTransform: "uppercase" }}>
      {children}
    </div>
  </div>
);

const Display: React.FC<{ children: React.ReactNode; size?: number; color?: string }> = ({
  children,
  size = 92,
  color = "white",
}) => (
  <div
    style={{
      fontFamily: "Rajdhani, sans-serif",
      fontWeight: 700,
      fontSize: size,
      letterSpacing: "0.04em",
      lineHeight: 0.92,
      color,
      textTransform: "uppercase",
    }}
  >
    {children}
  </div>
);

const Chain: React.FC<{ local: number; dimClean?: boolean; yOffset?: number }> = ({ local, dimClean, yOffset = 0 }) => {
  const progress = (local * 0.42) % 1;
  const seg = progress * (NODES.length - 1);
  const i = Math.min(NODES.length - 2, Math.floor(seg));
  const f = seg - i;
  const x = NODES[i].x + (NODES[i + 1].x - NODES[i].x) * f;
  const y = NODES[i].y + yOffset + (NODES[i + 1].y - NODES[i].y) * f;
  return (
    <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
      {NODES.slice(0, -1).map((n, idx) => {
        const m = NODES[idx + 1];
        const lit = seg > idx;
        return (
          <line
            key={idx}
            x1={n.x}
            y1={n.y + yOffset}
            x2={m.x}
            y2={m.y + yOffset}
            stroke={lit ? "rgba(111,250,255,0.85)" : "rgba(111,250,255,0.18)"}
            strokeWidth={lit ? 3 : 1.5}
          />
        );
      })}
      {NODES.map((n, idx) => {
        const on = seg + 0.15 > idx;
        const mule = n.mule && on;
        const fill = mule ? "#FF4D4D" : on ? "#E4C56A" : "rgba(255,255,255,0.18)";
        const r = mule ? 26 : 18;
        return (
          <g key={idx} opacity={dimClean && !n.mule ? 0.45 : 1}>
            <circle cx={n.x} cy={n.y + yOffset} r={r + 10} fill={mule ? "rgba(255,77,77,0.15)" : "rgba(111,250,255,0.06)"} />
            <circle cx={n.x} cy={n.y + yOffset} r={r} fill="#071016" stroke={fill} strokeWidth={3} />
            <text x={n.x} y={n.y + yOffset + 46} textAnchor="middle" fill="rgba(255,255,255,0.55)" fontSize={14} fontFamily="Inter">
              {`A${idx + 1}`}
            </text>
          </g>
        );
      })}
      <circle cx={x} cy={y} r={7} fill="#6FFAFF" />
      <circle cx={x} cy={y} r={16} fill="none" stroke="rgba(111,250,255,0.5)" strokeWidth={2} />
    </svg>
  );
};

const Hook: React.FC<{ local: number }> = ({ local }) => {
  const titleIn = interpolate(local, [0.15, 0.9], [40, 0], easeOut);
  const titleOp = interpolate(local, [0.1, 0.7], [0, 1], clamp);
  const subOp = interpolate(local, [1.1, 1.7], [0, 1], clamp);
  return (
    <AbsoluteFill>
      <Chain local={local} />
      <div style={{ position: "absolute", left: 140, top: 150, opacity: titleOp, transform: `translateY(${titleIn}px)` }}>
        <Kicker>Money laundering, in motion</Kicker>
        <Display size={108}>
          Funds don't
          <br />
          sit still.
        </Display>
        <div style={{ marginTop: 22, opacity: subOp, color: "#6FFAFF", fontFamily: "Rajdhani, sans-serif", fontSize: 42, letterSpacing: "0.18em", fontWeight: 600 }}>
          THEY HOP.
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Problem: React.FC<{ local: number }> = ({ local }) => {
  const card = interpolate(local, [0.2, 0.9], [30, 0], easeOut);
  return (
    <AbsoluteFill>
      <Chain local={local + 1.2} dimClean yOffset={-150} />
      <div style={{ position: "absolute", left: 120, bottom: 150, transform: `translateY(${card}px)`, maxWidth: 760 }}>
        <Kicker>The blind spot</Kicker>
        <Display size={72}>One payment looks clean.</Display>
        <div style={{ marginTop: 16, color: "rgba(255,255,255,0.72)", fontSize: 28, lineHeight: 1.35, maxWidth: 680 }}>
          The signal is the chain. Rebuilding it by hand is slow.
        </div>
      </div>
      <div
        style={{
          position: "absolute",
          right: 120,
          top: 180,
          width: 420,
          padding: "28px 28px 32px",
          borderRadius: 18,
          border: "1px solid rgba(255,77,77,0.35)",
          background: "rgba(8,10,14,0.72)",
          backdropFilter: "blur(8px)",
          opacity: interpolate(local, [0.4, 1.1], [0, 1], clamp),
        }}
      >
        <div style={{ color: "#FF8A8A", letterSpacing: "0.28em", fontSize: 13, fontWeight: 500 }}>MULE ACCOUNT</div>
        <div style={{ fontFamily: "Rajdhani, sans-serif", fontSize: 40, fontWeight: 700, marginTop: 8 }}>Moves someone else's money</div>
        <div style={{ marginTop: 18, color: "rgba(255,255,255,0.7)", fontSize: 18, lineHeight: 1.45 }}>
          A single transfer can look ordinary. A path of them is the pattern Detectra is built to surface.
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Intro: React.FC<{ local: number }> = ({ local }) => {
  const scale = interpolate(local, [0.1, 1.1], [0.92, 1], easeOut);
  const op = interpolate(local, [0.05, 0.6], [0, 1], clamp);
  const sweep = interpolate(local, [0.4, 1.8], [-40, 120], clamp);
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ opacity: 0.38 }}>
        <OffthreadVideo
          src={staticFile("clips/hero.mp4")}
          style={{ width: "100%", height: "100%", objectFit: "cover", filter: "saturate(1.15) contrast(1.05)" }}
          playbackRate={0.7}
        />
        <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(4,7,11,0.88) 0%, rgba(4,7,11,0.45) 55%, rgba(4,7,11,0.2) 100%)" }} />
      </AbsoluteFill>
      <div style={{ position: "absolute", left: 120, top: 250, opacity: op, transform: `scale(${scale})`, transformOrigin: "left center" }}>
        <Kicker>Project introduction</Kicker>
        <div style={{ position: "relative", display: "inline-block", overflow: "hidden" }}>
          <Display size={150}>Detectra</Display>
          <div
            style={{
              position: "absolute",
              top: 0,
              bottom: 0,
              left: `${sweep}%`,
              width: 70,
              background: "linear-gradient(90deg, transparent, rgba(111,250,255,0.45), transparent)",
              mixBlendMode: "screen",
              pointerEvents: "none",
            }}
          />
        </div>
        <div style={{ marginTop: 18, fontSize: 30, color: "rgba(255,255,255,0.82)", fontWeight: 500 }}>
          AI mule detection network
        </div>
        <div style={{ marginTop: 10, color: "#6FFAFF", letterSpacing: "0.22em", fontSize: 16, textTransform: "uppercase" }}>
          The intelligence layer of India's financial system
        </div>
      </div>
    </AbsoluteFill>
  );
};

const STAGES = [
  { n: "01", title: "Markov", body: "Learns normal money movement. Flags accounts whose steady-state behavior looks anomalous." },
  { n: "02", title: "BFS", body: "Walks the transaction graph hop by hop and assembles multi-hop chains." },
  { n: "03", title: "GNN", body: "Clusters those chains and scores which networks look like mule activity." },
];

const Solution: React.FC<{ local: number }> = ({ local }) => {
  return (
    <AbsoluteFill style={{ padding: "140px 110px" }}>
      <Kicker>Solution</Kicker>
      <Display size={68}>Three stages. One chain.</Display>
      <div style={{ display: "flex", gap: 28, marginTop: 54 }}>
        {STAGES.map((s, i) => {
          const delay = 0.25 + i * 0.45;
          const y = interpolate(local, [delay, delay + 0.6], [40, 0], easeOut);
          const op = interpolate(local, [delay, delay + 0.45], [0, 1], clamp);
          const on = local > delay + 0.2;
          return (
            <div
              key={s.n}
              style={{
                flex: 1,
                opacity: op,
                transform: `translateY(${y}px)`,
                padding: "32px 28px 36px",
                borderRadius: 20,
                background: on ? "rgba(111,250,255,0.06)" : "rgba(255,255,255,0.03)",
                border: `1px solid ${on ? "rgba(111,250,255,0.45)" : "rgba(255,255,255,0.08)"}`,
                boxShadow: on ? "0 0 40px rgba(111,250,255,0.08)" : "none",
                position: "relative",
              }}
            >
              <div style={{ color: "#6FFAFF", fontFamily: "Rajdhani, sans-serif", fontSize: 22, letterSpacing: "0.2em" }}>{s.n}</div>
              <div style={{ fontFamily: "Rajdhani, sans-serif", fontWeight: 700, fontSize: 54, marginTop: 8 }}>{s.title}</div>
              <div style={{ marginTop: 12, color: "rgba(255,255,255,0.72)", fontSize: 22, lineHeight: 1.4 }}>{s.body}</div>
              {i < 2 && (
                <div style={{ position: "absolute", right: -22, top: "46%", color: "#6FFAFF", fontSize: 28 }}>→</div>
              )}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

const FLOW = ["CSV", "Flask API", "Markov", "BFS", "GNN", "Three.js"];

const Architecture: React.FC<{ local: number }> = ({ local }) => {
  return (
    <AbsoluteFill style={{ padding: "130px 100px" }}>
      <div style={{ display: "flex", gap: 48 }}>
        <div style={{ flex: 1.15 }}>
          <Kicker>System flow</Kicker>
          <Display size={64}>From file to graph.</Display>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, marginTop: 36, alignItems: "center" }}>
            {FLOW.map((label, i) => {
              const delay = 0.2 + i * 0.18;
              const op = interpolate(local, [delay, delay + 0.35], [0, 1], clamp);
              const x = interpolate(local, [delay, delay + 0.45], [16, 0], easeOut);
              return (
                <React.Fragment key={label}>
                  <div
                    style={{
                      opacity: op,
                      transform: `translateX(${x}px)`,
                      padding: "14px 18px",
                      borderRadius: 12,
                      border: "1px solid rgba(111,250,255,0.35)",
                      background: "rgba(111,250,255,0.06)",
                      fontFamily: "Rajdhani, sans-serif",
                      fontWeight: 700,
                      fontSize: 26,
                      letterSpacing: "0.06em",
                    }}
                  >
                    {label}
                  </div>
                  {i < FLOW.length - 1 && <div style={{ color: "#6FFAFF", opacity: op }}>→</div>}
                </React.Fragment>
              );
            })}
          </div>
          <div style={{ display: "flex", gap: 16, marginTop: 28 }}>
            {[
              ["SAR Intel", "Retrieval over AML and KYC documents, then a drafted narrative"],
              ["RBI Brain", "Compliance questions grounded in the local legal context"],
            ].map(([h, b], i) => (
              <div
                key={h}
                style={{
                  flex: 1,
                  padding: 20,
                  borderRadius: 16,
                  border: "1px solid rgba(228,197,106,0.28)",
                  background: "rgba(228,197,106,0.05)",
                  opacity: interpolate(local, [1.3 + i * 0.2, 1.8 + i * 0.2], [0, 1], clamp),
                }}
              >
                <div style={{ color: "#E4C56A", fontFamily: "Rajdhani, sans-serif", fontSize: 26, fontWeight: 700 }}>{h}</div>
                <div style={{ marginTop: 6, color: "rgba(255,255,255,0.7)", fontSize: 16, lineHeight: 1.4 }}>{b}</div>
              </div>
            ))}
          </div>
        </div>
        <Plate src={staticFile("stills/upload.jpg")} local={local} caption="Upload & Analyze" />
      </div>
    </AbsoluteFill>
  );
};

const Plate: React.FC<{ src: string; local: number; caption: string; video?: boolean; rate?: number }> = ({
  src,
  local,
  caption,
  video,
  rate = 1,
}) => {
  const tilt = interpolate(local, [0, 8], [7, 2], clamp);
  const zoom = interpolate(local, [0, 10], [1.08, 1.16], clamp);
  const op = interpolate(local, [0.1, 0.55], [0, 1], clamp);
  return (
    <div style={{ width: 760, opacity: op, perspective: 1400 }}>
      <div
        style={{
          borderRadius: 18,
          overflow: "hidden",
          border: "1px solid rgba(111,250,255,0.32)",
          boxShadow: "0 30px 80px rgba(0,0,0,0.45), 0 0 40px rgba(111,250,255,0.08)",
          transform: `rotateY(${-tilt}deg) rotateX(4deg)`,
          position: "relative",
          height: 460,
          background: "#000",
        }}
      >
        {video ? (
          <OffthreadVideo
            src={src}
            playbackRate={rate}
            style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})` }}
          />
        ) : (
          <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})` }} />
        )}
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            top: `${(local * 18) % 100}%`,
            height: 2,
            background: "linear-gradient(90deg, transparent, rgba(111,250,255,0.7), transparent)",
            opacity: 0.7,
          }}
        />
      </div>
      <div style={{ marginTop: 12, color: "rgba(111,250,255,0.8)", letterSpacing: "0.28em", fontSize: 13, textTransform: "uppercase" }}>
        {caption}
      </div>
    </div>
  );
};

const Callout: React.FC<{ x?: number; y?: number; label: string; value: string; delay: number; local: number; tone?: string }> = ({
  x = 0, y = 0, label, value, delay, local, tone = "#6FFAFF",
}) => {
  const op = interpolate(local, [delay, delay + 0.35], [0, 1], clamp);
  const shift = interpolate(local, [delay, delay + 0.5], [12, 0], easeOut);
  return (
    <div
      style={{
        position: "relative",
        left: x,
        top: y,
        opacity: op,
        transform: `translateY(${shift}px)`,
        padding: "12px 16px",
        borderRadius: 12,
        background: "rgba(4,7,11,0.78)",
        border: `1px solid ${tone}55`,
        boxShadow: `0 10px 30px rgba(0,0,0,0.35)`,
      }}
    >
      <div style={{ color: tone, fontSize: 12, letterSpacing: "0.22em", textTransform: "uppercase" }}>{label}</div>
      <div style={{ fontFamily: "Rajdhani, sans-serif", fontWeight: 700, fontSize: 28, marginTop: 2 }}>{value}</div>
    </div>
  );
};

const Demo: React.FC<{ local: number; dur: number }> = ({ local, dur }) => {
  const rate = Math.min(1, 15.5 / Math.max(dur, 1));
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left: 72, top: 150, width: 380 }}>
        <Kicker>Recorded in Detectra</Kicker>
        <Display size={52}>The live graph.</Display>
        <div style={{ marginTop: 8, color: "rgba(255,255,255,0.6)", fontSize: 16, letterSpacing: "0.08em", textTransform: "uppercase" }}>
          Synthetic transaction file
        </div>
        <div style={{ marginTop: 28, display: "flex", flexDirection: "column", gap: 14 }}>
          <Callout local={local} delay={0.3} x={0} y={0} label="This run" value="696 accounts" />
          <Callout local={local} delay={0.7} x={0} y={0} label="Edges in view" value="1,374 transactions" />
          <Callout local={local} delay={1.2} x={0} y={0} label="Selected node" value="Confirmed mule" tone="#FF8A8A" />
        </div>
      </div>
      <div style={{ position: "absolute", left: 500, top: 140, right: 56, bottom: 130 }}>
        <div
          style={{
            height: "100%",
            borderRadius: 20,
            overflow: "hidden",
            border: "1px solid rgba(111,250,255,0.28)",
            boxShadow: "0 40px 100px rgba(0,0,0,0.5)",
            position: "relative",
          }}
        >
          <OffthreadVideo
            src={staticFile("clips/graph.mp4")}
            playbackRate={rate}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Spiral: React.FC<{ local: number }> = ({ local }) => {
  const rings = [70, 130, 190, 250];
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left: 180, top: 180 }}>
        <Kicker>Spiral tracking</Kicker>
        <Display size={70}>
          A verdict
          <br />
          for the whole network.
        </Display>
        <div style={{ marginTop: 28, maxWidth: 620, color: "rgba(255,255,255,0.75)", fontSize: 24, lineHeight: 1.45 }}>
          Layers walk outward from a Markov seed. Every layer still holding a mule marks the network mule. One clean layer, and it does not.
        </div>
      </div>
      <svg width={760} height={760} style={{ position: "absolute", right: 80, top: 160 }}>
        {rings.map((r, i) => {
          const op = interpolate(local, [0.2 + i * 0.28, 0.6 + i * 0.28], [0, 1], clamp);
          const mule = i !== 2;
          return (
            <circle
              key={r}
              cx={380}
              cy={340}
              r={r}
              fill="none"
              stroke={mule ? "rgba(255,77,77,0.75)" : "rgba(111,250,255,0.85)"}
              strokeWidth={i === 2 ? 4 : 2}
              opacity={op}
              strokeDasharray={i === 2 ? "8 6" : undefined}
            />
          );
        })}
        <circle cx={380} cy={340} r={18} fill="#FF4D4D" opacity={interpolate(local, [0.15, 0.5], [0, 1], clamp)} />
        <text x={380} y={620} textAnchor="middle" fill="#6FFAFF" fontFamily="Rajdhani" fontSize={28} fontWeight={700}>
          CLEAN LAYER → NON-MULE
        </text>
      </svg>
    </AbsoluteFill>
  );
};

const Sar: React.FC<{ local: number }> = ({ local }) => {
  const y = interpolate(local, [0.4, 8], [0, -12], clamp);
  return (
    <AbsoluteFill style={{ padding: "120px 90px" }}>
      <div style={{ display: "flex", gap: 40, alignItems: "center" }}>
        <div style={{ width: 520 }}>
          <Kicker>SAR Intel</Kicker>
          <Display size={64}>The chain, written up.</Display>
          <div style={{ marginTop: 20, color: "rgba(255,255,255,0.75)", fontSize: 24, lineHeight: 1.45 }}>
            A suspicious activity report drafted from the case, grounded in local AML and KYC documents.
          </div>
          <div style={{ marginTop: 28, display: "flex", flexDirection: "column", gap: 12 }}>
            {["Retrieval over the legal document set", "Narrative written by the language model", "This draft cites the PMLA, 2002"].map((line, i) => (
              <div
                key={line}
                style={{
                  opacity: interpolate(local, [0.4 + i * 0.35, 0.9 + i * 0.35], [0, 1], clamp),
                  padding: "12px 14px",
                  borderLeft: "2px solid #6FFAFF",
                  color: "rgba(255,255,255,0.86)",
                  fontSize: 20,
                }}
              >
                {line}
              </div>
            ))}
          </div>
        </div>
        <div style={{ flex: 1, transform: `translateY(${y}%)` }}>
          <Plate src={staticFile("stills/sar.jpg")} local={local} caption="Recorded SAR draft" />
        </div>
      </div>
    </AbsoluteFill>
  );
};

const METRICS = [
  { label: "Recall", value: 100, suffix: "%", note: "Every labeled mule caught" },
  { label: "Precision", value: 44.3, suffix: "%", note: "False positives remain" },
  { label: "F1", value: 0.61, suffix: "", note: "Balance of the two" },
  { label: "Accuracy", value: 74.8, suffix: "%", note: "500 accounts" },
];

const Metrics: React.FC<{ local: number }> = ({ local }) => {
  return (
    <AbsoluteFill style={{ padding: "140px 110px" }}>
      <Kicker>Synthetic evaluation</Kicker>
      <Display size={60}>500 accounts. 100 labeled mules.</Display>
      <div style={{ color: "rgba(255,255,255,0.6)", marginTop: 10, fontSize: 20 }}>
        Markov seed stage and BFS chains, measured against ground truth on the synthetic set. Not a production claim.
      </div>
      <div style={{ display: "flex", gap: 22, marginTop: 48 }}>
        {METRICS.map((m, i) => {
          const delay = 0.3 + i * 0.22;
          const p = interpolate(local, [delay, delay + 0.9], [0, 1], easeOut);
          const shown = m.value < 2 ? (m.value * p).toFixed(2) : (m.value * p).toFixed(m.value >= 100 ? 0 : 1);
          return (
            <div
              key={m.label}
              style={{
                flex: 1,
                padding: "28px 22px",
                borderRadius: 18,
                background: "rgba(255,255,255,0.03)",
                border: "1px solid rgba(111,250,255,0.22)",
              }}
            >
              <div style={{ letterSpacing: "0.22em", color: "#6FFAFF", fontSize: 14 }}>{m.label.toUpperCase()}</div>
              <div style={{ fontFamily: "Rajdhani, sans-serif", fontWeight: 700, fontSize: 78, lineHeight: 1, marginTop: 8 }}>
                {shown}
                <span style={{ fontSize: 36 }}>{m.suffix}</span>
              </div>
              <div style={{ color: "rgba(255,255,255,0.62)", marginTop: 8, fontSize: 18 }}>{m.note}</div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

const MODULES = [
  ["RBI Brain", "Compliance Q&A"],
  ["Banks", "Exposure and trends"],
  ["Sankey", "Cross-bank flows"],
  ["Spiral & Timeline", "Layered investigation"],
  ["Verification", "Case review"],
  ["Audit", "Action trail"],
];

const Modules: React.FC<{ local: number }> = ({ local }) => (
  <AbsoluteFill style={{ padding: "150px 120px" }}>
    <Kicker>Around the core</Kicker>
    <Display size={68}>One console. Several desks.</Display>
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 22, marginTop: 48 }}>
      {MODULES.map(([name, body], i) => {
        const delay = 0.15 + i * 0.12;
        const op = interpolate(local, [delay, delay + 0.35], [0, 1], clamp);
        const y = interpolate(local, [delay, delay + 0.5], [24, 0], easeOut);
        return (
          <div
            key={name}
            style={{
              opacity: op,
              transform: `translateY(${y}px)`,
              padding: "26px 24px",
              borderRadius: 16,
              border: "1px solid rgba(111,250,255,0.2)",
              background: "linear-gradient(180deg, rgba(111,250,255,0.07), rgba(255,255,255,0.02))",
            }}
          >
            <div style={{ fontFamily: "Rajdhani, sans-serif", fontWeight: 700, fontSize: 36 }}>{name}</div>
            <div style={{ marginTop: 6, color: "rgba(255,255,255,0.65)", fontSize: 18 }}>{body}</div>
          </div>
        );
      })}
    </div>
  </AbsoluteFill>
);

const Close: React.FC<{ local: number }> = ({ local }) => {
  const op = interpolate(local, [0.1, 0.7], [0, 1], clamp);
  const scale = interpolate(local, [0.1, 1.2], [0.94, 1], easeOut);
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
      <div style={{ textAlign: "center", opacity: op, transform: `scale(${scale})` }}>
        <div style={{ color: "#6FFAFF", letterSpacing: "0.5em", fontSize: 14, marginBottom: 18 }}>DETECTRA</div>
        <Display size={120}>Trace the hop.</Display>
        <div style={{ fontFamily: "Rajdhani, sans-serif", fontWeight: 600, fontSize: 54, color: "rgba(255,255,255,0.88)", marginTop: 8 }}>
          See the chain. Write the report.
        </div>
        <div style={{ marginTop: 28, letterSpacing: "0.28em", fontSize: 15, color: "rgba(111,250,255,0.75)", textTransform: "uppercase" }}>
          AI mule detection network
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Chrome: React.FC<{ t: number }> = ({ t }) => {
  const active = [...WINDOWS].reverse().find((w) => t >= w.winStart) ?? WINDOWS[0];
  const [num, label] = CHAPTER[active.id];
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{ position: "absolute", top: 36, left: 48, right: 48, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <svg width="22" height="26" viewBox="0 0 22 26">
            <path d="M11 1 L21 6 V14 C21 20 11 25 11 25 C11 25 1 20 1 14 V6 Z" fill="none" stroke="#6FFAFF" strokeWidth="1.6" />
          </svg>
          <div style={{ fontFamily: "Rajdhani, sans-serif", fontWeight: 700, letterSpacing: "0.22em", fontSize: 20 }}>DETECTRA</div>
        </div>
        <div style={{ color: "rgba(255,255,255,0.72)", letterSpacing: "0.22em", fontSize: 14 }}>
          <span style={{ color: "#6FFAFF" }}>{num}</span>
          <span style={{ opacity: 0.45 }}>  /  </span>
          {label.toUpperCase()}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const pretty = (text: string) =>
  text
    .replace(/\bA I\b/g, "AI")
    .replace(/\bR B I\b/g, "RBI")
    .replace(/\bF one\b/g, "F1")
    .replace(/\s+/g, " ")
    .trim();

const Subtitles: React.FC<{ t: number }> = ({ t }) => {
  const cue = CUES.find((c) => t >= c.start && t <= c.end + 0.12);
  if (!cue) return null;
  const op = interpolate(t, [cue.start, cue.start + 0.12, cue.end, cue.end + 0.12], [0, 1, 1, 0], clamp);
  return (
    <div
      style={{
        position: "absolute",
        left: 180,
        right: 180,
        bottom: 36,
        textAlign: "center",
        opacity: op,
      }}
    >
      <span
        style={{
          display: "inline-block",
          maxWidth: 1400,
          background: "rgba(4,7,11,0.78)",
          border: "1px solid rgba(111,250,255,0.18)",
          color: "white",
          fontSize: 28,
          lineHeight: 1.35,
          padding: "10px 22px",
          borderRadius: 10,
          fontFamily: "Inter, sans-serif",
        }}
      >
        {pretty(cue.text)}
      </span>
    </div>
  );
};
