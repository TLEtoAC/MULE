import React from "react";
import { Composition } from "remotion";
import { Film } from "./Film";
import timeline from "./timeline.json";

const fps = 30;

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Detectra"
      component={Film}
      durationInFrames={Math.ceil(timeline.durationSec * fps)}
      fps={fps}
      width={1920}
      height={1080}
    />
  );
};
