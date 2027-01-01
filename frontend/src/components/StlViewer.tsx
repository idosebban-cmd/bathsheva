import { useEffect, useMemo, useState } from "react";
import { useLoader } from "@react-three/fiber";
import * as THREE from "three";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";
import { ViewerStage } from "./ModelViewer";

function Stl({ url, colour, edges }: { url: string; colour: string; edges: boolean }) {
  const geometry = useLoader(STLLoader, url);
  // Flat shading, no smoothing: each triangle is lit on its own, so any facet in the file shows.
  const material = useMemo(
    () => new THREE.MeshStandardMaterial({ color: colour, flatShading: true, roughness: 0.5, metalness: 0, side: THREE.DoubleSide }),
    [colour],
  );
  const wire = useMemo(() => (edges ? new THREE.WireframeGeometry(geometry) : null), [geometry, edges]);
  useEffect(() => () => material.dispose(), [material]);
  useEffect(() => () => wire?.dispose(), [wire]);
  // STL files are Z-up; the stage is Y-up.
  return (
    <group rotation={[-Math.PI / 2, 0, 0]}>
      <mesh geometry={geometry} material={material} castShadow />
      {wire && (
        <lineSegments geometry={wire}>
          <lineBasicMaterial color="#1d1d1d" transparent opacity={0.35} />
        </lineSegments>
      )}
    </group>
  );
}

/** One print part's STL on its own: orbit, zoom and pan; flat shaded; optional triangle edges. */
export default function StlViewer({ url, colour }: { url: string; colour: string }) {
  const [edges, setEdges] = useState(false);
  return (
    <div className="stl-viewer">
      <ViewerStage fitKey={url} shadowScale={400} margin={1.4}>
        <Stl url={url} colour={colour} edges={edges} />
      </ViewerStage>
      <label className="small stl-edges">
        <input type="checkbox" checked={edges} onChange={(e) => setEdges(e.target.checked)} /> Show triangle edges
      </label>
    </div>
  );
}
