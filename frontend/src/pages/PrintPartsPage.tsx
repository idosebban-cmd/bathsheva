import { Suspense, useEffect, useState } from "react";
import { api, errorText, type PrintPart, type PrintSet } from "../api";
import StlViewer from "../components/StlViewer";
import { useProject } from "../components/useProject";

const size = (s: number[]) => s.map((v) => v.toFixed(1)).join(" × ");
const mb = (b: number | null) => (b == null ? "" : `${(b / 1e6).toFixed(1)} MB`);

function PartTable({ parts, selected, onSelect, testPieces }: {
  parts: PrintPart[];
  selected: PrintPart | null;
  onSelect: (p: PrintPart) => void;
  testPieces?: boolean;
}) {
  return (
    <table className="print-parts">
      <thead>
        <tr>
          <th>{testPieces ? "Test piece" : "Part"}</th>
          <th className="num">Qty</th>
          <th className="num">Size (mm)</th>
          <th>File</th>
        </tr>
      </thead>
      <tbody>
        {parts.map((p) => (
          <tr key={p.file} className={selected?.file === p.file ? "selected" : ""} onClick={() => onSelect(p)}
            tabIndex={0} onKeyDown={(e) => e.key === "Enter" && onSelect(p)}>
            <td>
              <span className="swatch" style={{ background: p.colour }} /> {p.name}
            </td>
            <td className="num">{p.qty}</td>
            <td className="num nowrap">{size(p.size_mm)}</td>
            <td className="small mono">{p.file.split("/").pop()}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function PrintPartsPage() {
  const { project } = useProject();
  const [sets, setSets] = useState<PrintSet[] | null>(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<PrintPart | null>(null);

  useEffect(() => {
    api.get<{ sets: PrintSet[] }>(`/api/projects/${project.id}/print-parts`)
      .then((r) => setSets(r.sets))
      .catch((e) => setError(errorText(e)));
  }, [project.id]);

  if (error) return <p className="error">{error}</p>;
  if (!sets) return <p>Loading…</p>;
  if (sets.length === 0)
    return (
      <section>
        <h2>Print parts</h2>
        <p className="muted">{project.product?.label ?? "This product"} has no 3D-print set yet.</p>
      </section>
    );

  return (
    <section>
      <h2>Print parts</h2>
      <p className="muted">
        The STL files that go to the printer, one part at a time. Click a part to open it on its own: drag to rotate, scroll to
        zoom, right-drag to pan. It is shaded flat, with no smoothing, so any facet in the file shows.
      </p>
      {sets.map((s) => (
        <div key={s.key} className="print-set">
          <h3>{s.title}</h3>
          {!s.built ? (
            <p className="muted">Not built yet: run <code>scripts/build_resin_print.py</code> ({s.folder}).</p>
          ) : (
            <div className="print-layout">
              <div className="print-list">
                <p className="small muted">
                  {s.parts.length} parts in <code>{s.folder}/stl</code>
                  {s.stl_tolerance_mm != null && `, exported within ${s.stl_tolerance_mm} mm and ${s.stl_angular_rad} rad`}.
                </p>
                <PartTable parts={s.parts} selected={selected} onSelect={setSelected} />
                {s.test_pieces.length > 0 && (
                  <>
                    <h4>Joint test pieces</h4>
                    <PartTable parts={s.test_pieces} selected={selected} onSelect={setSelected} testPieces />
                  </>
                )}
              </div>
              <div className="print-view">
                {selected && s.parts.concat(s.test_pieces).some((p) => p.file === selected.file) ? (
                  <>
                    <Suspense fallback={<div className="viewer empty">Loading {selected.file}…</div>}>
                      <StlViewer key={selected.url} url={selected.url} colour={selected.colour} />
                    </Suspense>
                    <div className="print-info">
                      <strong>{selected.name}</strong> × {selected.qty} · {size(selected.size_mm)} mm
                      {selected.volume_ml != null && ` · ${selected.volume_ml} ml`}
                      <br />
                      <span className="small">
                        <span className="mono">{selected.file}</span>
                        {selected.triangles != null && ` · ${selected.triangles.toLocaleString("en-GB")} triangles`}
                        {selected.dev_max_mm != null && ` · max ${selected.dev_max_mm.toFixed(4)} mm from the CAD surface`}
                        {selected.bytes != null && ` · ${mb(selected.bytes)}`} ·{" "}
                        <a href={selected.url} download>Download STL</a>
                      </span>
                      {(selected.resin || selected.paint) && (
                        <div className="small muted">{[selected.resin, selected.paint && `paint: ${selected.paint}`].filter(Boolean).join(" · ")}</div>
                      )}
                    </div>
                  </>
                ) : (
                  <div className="viewer empty">Click a part to open it.</div>
                )}
              </div>
            </div>
          )}
        </div>
      ))}
    </section>
  );
}
