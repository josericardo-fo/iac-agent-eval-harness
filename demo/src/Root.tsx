import "./index.css";
import { Composition } from "remotion";
import { Cena, calculateCenaMetadata } from "./Cena";
import task130 from "../public/task-130.json";
import { FPS } from "./timeline";
import type { SceneData } from "./types";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Cena"
      component={Cena}
      durationInFrames={30 * FPS}
      fps={FPS}
      width={1920}
      height={1080}
      defaultProps={task130 as SceneData}
      calculateMetadata={calculateCenaMetadata}
    />
  );
};
