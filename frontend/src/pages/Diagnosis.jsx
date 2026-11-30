import { useEffect, useRef, useState } from "react";
import {
  CircleCheck, FlaskConical, Leaf, PawPrint, ScanLine, ShieldCheck, Stethoscope, Upload, Video, X,
} from "lucide-react";
import { api } from "../api.js";
import { PageHero, timeAgo } from "../components/ui.jsx";

const DETECTOR = {
  "open-source-cv": "Open-source vision model",
  "groq-vision": "AI vision model",
  heuristic: "Offline analysis",
};

export default function Diagnosis() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [subject, setSubject] = useState("plant");
  const [cropHint, setCropHint] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);
  const inputRef = useRef();

  useEffect(() => { api.diagnosisHistory().then(setHistory).catch(() => {}); }, [result]);

  function pick(f) {
    if (!f) return;
    setFile(f);
    setResult(null);
    setError("");
    setPreview(f.type.startsWith("image") ? URL.createObjectURL(f) : "");
  }

  function clear() {
    setFile(null);
    setPreview("");
    setResult(null);
  }

  async function submit() {
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("subject", subject);
      if (cropHint) form.append("crop_hint", cropHint);
      setResult(await api.diagnose(form));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const pct = result ? Math.round((result.confidence || 0) * 100) : 0;
  const healthy = result && /healthy/i.test(result.disease_name);

  return (
    <div className="fade-up">
      <PageHero image="/img/hero-diagnosis.jpg" eyebrow="Disease diagnosis" title="Catch disease before it spreads.">
        Upload a photo or short video of a crop or animal. You get the likely disease, its cause, what to do today and how to prevent it.
      </PageHero>

      <div className="diag-grid">
        <div className="card">
          <div className="segmented block mb-3">
            <button className={subject === "plant" ? "active" : ""} onClick={() => setSubject("plant")}><Leaf size={16} /> Plant or crop</button>
            <button className={subject === "animal" ? "active" : ""} onClick={() => setSubject("animal")}><PawPrint size={16} /> Animal or livestock</button>
          </div>

          {preview ? (
            <div className="preview">
              <img src={preview} alt="Selected sample" />
              {busy && <><div className="scan-tint" /><div className="scanline" /></>}
              {!busy && <button className="icon-btn remove" onClick={clear} aria-label="Remove"><X size={18} /></button>}
            </div>
          ) : (
            <div
              className={"dropzone" + (drag ? " drag" : "")}
              onClick={() => inputRef.current.click()}
              onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
              onDragLeave={() => setDrag(false)}
              onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]); }}
              style={{ cursor: "pointer" }}
            >
              <span className="dz-icon">{file ? <Video size={26} /> : <Upload size={26} />}</span>
              <strong>{file ? file.name : "Click to upload, or drop a file here"}</strong>
              <span className="small muted">{file ? "Video ready. Frames will be sampled for analysis." : "JPG, PNG or MP4, up to 25 MB"}</span>
            </div>
          )}
          <input ref={inputRef} type="file" accept="image/*,video/*" hidden onChange={(e) => pick(e.target.files[0])} />

          <div className="field mt-3">
            <label>{subject === "animal" ? "Animal (optional)" : "Crop (optional, improves accuracy)"}</label>
            <input className="input" value={cropHint} onChange={(e) => setCropHint(e.target.value)}
              placeholder={subject === "animal" ? "e.g. cattle, goat, poultry" : "e.g. tomato, maize, cassava"} />
          </div>
          {error && <div className="alert danger mb-3">{error}</div>}
          <button className="btn primary lg block" disabled={!file || busy} onClick={submit}>
            {busy ? <><span className="spinner" /> Analysing sample</> : <><ScanLine size={18} /> Diagnose now</>}
          </button>
        </div>

        <div className="card pad-0">
          {!result ? (
            <div className="empty">
              <span className="empty-icon"><Stethoscope size={28} /></span>
              <h3>Your diagnosis will appear here</h3>
              <p>Choose plant or animal, upload a clear, close-up photo of the affected area, then tap Diagnose now.</p>
            </div>
          ) : (
            <>
              <div className={"result-banner " + (healthy ? "healthy" : "sick")}>
                {healthy ? <CircleCheck size={20} /> : <ShieldCheck size={20} />}
                {healthy ? "Looks healthy" : "Disease detected"}
                <span className="grow" />
                <span className="badge">{DETECTOR[result.detector] || "AI analysis"}</span>
              </div>
              <div style={{ padding: "20px 22px 8px" }}>
                <div className="result-title">{result.disease_name}</div>
                <div className="meter mt-2">
                  <div className="meter-track"><div className={"meter-fill " + (pct >= 70 ? "high" : pct >= 40 ? "mid" : "low")} style={{ width: `${pct}%` }} /></div>
                  <span className="small strong">{pct}% confidence</span>
                </div>
                {result.model && <div className="xs muted mt-1">Model: {result.model}</div>}
              </div>
              <div style={{ padding: "8px 22px 20px" }}>
                <div className="result-section">
                  <span className="rs-icon"><FlaskConical size={18} /></span>
                  <div><h4>Cause</h4><p className="text-2">{result.cause}</p></div>
                </div>
                <div className="result-section today">
                  <span className="rs-icon"><Stethoscope size={18} /></span>
                  <div><h4>What to do today</h4><p>{result.immediate_solution}</p></div>
                </div>
                <div className="result-section">
                  <span className="rs-icon"><ShieldCheck size={18} /></span>
                  <div>
                    <h4>Prevention</h4>
                    <ul className="checklist">
                      {result.prevention_strategies.map((s, i) => <li key={i}><CircleCheck size={16} /> {s}</li>)}
                    </ul>
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      </div>

      {history.length > 0 && (
        <>
          <h2 className="section-title mt-4">Recent diagnoses</h2>
          <div className="grid cols-4 keep-2">
            {history.slice(0, 8).map((h) => (
              <div key={h.id} className="card pad-0 scan-card" onClick={() => setResult(h)}>
                {h.thumbnail ? (
                  <img className="scan-img" src={h.thumbnail} alt="" />
                ) : (
                  <div className="scan-img">{h.subject === "animal" ? <PawPrint size={26} /> : <Leaf size={26} />}</div>
                )}
                <div className="scan-body">
                  <strong className="clamp-2">{h.disease_name}</strong>
                  <div className="xs muted mt-1">{h.crop_hint ? `${h.crop_hint} · ` : ""}{timeAgo(h.created_at)}</div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
