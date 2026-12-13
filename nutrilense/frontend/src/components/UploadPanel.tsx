import { useEffect, useRef, useState } from "react";

interface Props {
  busy: boolean;
  onAnalyze: (file: File, flatten: boolean, productName: string, enhance: boolean) => void;
}

type InputMode = "upload" | "camera";

export default function UploadPanel({ busy, onAnalyze }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [drag, setDrag] = useState(false);
  const [mode, setMode] = useState<InputMode>("upload");

  // Camera state
  const videoRef = useRef<HTMLVideoElement>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);

  /* ── Preview URL lifecycle ── */
  useEffect(() => {
    if (!file) return setPreview(null);
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  /* ── Stop camera when switching away from camera mode ── */
  useEffect(() => {
    if (mode !== "camera") stopCamera();
  }, [mode]);

  /* ── Clean up stream on unmount ── */
  useEffect(() => {
    return () => { stream?.getTracks().forEach((t) => t.stop()); };
  }, [stream]);

  /* ── File picker helper ── */
  const pick = (f: File | undefined | null) => {
    if (f && f.type.startsWith("image/")) setFile(f);
  };

  /* ── Camera helpers ── */
  const startCamera = async () => {
    setCameraError(null);
    try {
      const s = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 1920 }, height: { ideal: 1080 } },
      });
      setStream(s);
      setCameraActive(true);
      // attach after state flush
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = s;
          videoRef.current.play().catch(() => {});
        }
      }, 50);
    } catch (err) {
      const e = err as DOMException;
      if (e.name === "NotAllowedError") {
        setCameraError("Camera access denied. Please allow camera permissions in your browser settings.");
      } else if (e.name === "NotFoundError") {
        setCameraError("No camera detected on this device.");
      } else {
        setCameraError("Could not start camera: " + e.message);
      }
    }
  };

  const stopCamera = () => {
    stream?.getTracks().forEach((t) => t.stop());
    setStream(null);
    setCameraActive(false);
  };

  const capturePhoto = () => {
    if (!videoRef.current) return;
    const video = videoRef.current;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d")!.drawImage(video, 0, 0);
    canvas.toBlob((blob) => {
      if (blob) {
        const captured = new File([blob], `capture_${Date.now()}.jpg`, { type: "image/jpeg" });
        setFile(captured);
        stopCamera();
      }
    }, "image/jpeg", 0.95);
  };

  const retake = () => {
    setFile(null);
    setPreview(null);
    startCamera();
  };

  return (
    <div>
      {/* ── Mode Toggle ── */}
      <div className="mb-3 flex rounded-xl border border-forest-200 bg-white overflow-hidden">
        <button
          type="button"
          onClick={() => setMode("upload")}
          className={`flex-1 py-2 text-xs font-bold transition-colors flex items-center justify-center gap-1.5 ${
            mode === "upload"
              ? "bg-forest-800 text-white"
              : "text-forest-700 hover:bg-forest-50"
          }`}
        >
          <span>📂</span> Upload Photo
        </button>
        <button
          type="button"
          onClick={() => setMode("camera")}
          className={`flex-1 py-2 text-xs font-bold transition-colors flex items-center justify-center gap-1.5 ${
            mode === "camera"
              ? "bg-forest-800 text-white"
              : "text-forest-700 hover:bg-forest-50"
          }`}
        >
          <span>📷</span> Live Camera
        </button>
      </div>

      {/* ── Upload Mode ── */}
      {mode === "upload" && (
        <div
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]); }}
          className={`flex min-h-[200px] flex-col items-center justify-center rounded-2xl border-2 border-dashed p-4 text-center transition-colors ${
            drag ? "border-forest-500 bg-forest-50" : "border-forest-200 bg-white"
          }`}
        >
          {preview ? (
            <img src={preview} alt="Selected label" className="max-h-72 rounded-xl object-contain shadow-xs" />
          ) : (
            <div className="py-4">
              <span className="text-3xl block mb-2">📸</span>
              <p className="max-w-xs text-xs text-forest-800 leading-relaxed">
                Drop a photo of the food packaging back here, or browse files. Make sure the ingredients and nutrition table are in focus.
              </p>
            </div>
          )}
          <div className="mt-3 flex flex-wrap justify-center gap-2">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="rounded-xl bg-forest-700 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-forest-800 transition-all hover:scale-[1.02]"
            >
              {file ? "Choose Another Photo" : "Upload Food Label Photo"}
            </button>
          </div>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            className="sr-only"
            onChange={(e) => pick(e.target.files?.[0])}
            aria-label="Upload label photo"
          />
        </div>
      )}

      {/* ── Live Camera Mode ── */}
      {mode === "camera" && (
        <div className="flex min-h-[220px] flex-col items-center justify-center rounded-2xl border-2 border-forest-200 bg-white p-3 text-center overflow-hidden">
          {/* Error state */}
          {cameraError && !cameraActive && !preview && (
            <div className="text-center space-y-2 py-4">
              <span className="text-3xl">🚫</span>
              <p className="text-xs text-red-700 font-semibold max-w-xs">{cameraError}</p>
              <button
                type="button"
                onClick={startCamera}
                className="rounded-xl bg-forest-700 px-4 py-2 text-xs font-bold text-white hover:bg-forest-800 transition-all"
              >
                Try Again
              </button>
            </div>
          )}

          {/* Idle — camera not started yet, no photo yet */}
          {!cameraActive && !preview && !cameraError && (
            <div className="space-y-3 py-4">
              <span className="text-4xl block">📷</span>
              <p className="text-xs text-forest-800 max-w-xs leading-relaxed">
                Point your camera at the food label's ingredient list or nutrition facts panel and capture directly.
              </p>
              <button
                type="button"
                onClick={startCamera}
                className="rounded-xl bg-forest-700 px-5 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-forest-800 transition-all hover:scale-[1.02]"
              >
                🟢 Start Camera
              </button>
            </div>
          )}

          {/* Live viewfinder */}
          {cameraActive && !preview && (
            <div className="w-full space-y-2">
              <div className="relative rounded-xl overflow-hidden bg-black">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className="w-full max-h-56 object-cover rounded-xl"
                />
                {/* Scan guide overlay */}
                <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                  <div className="border-2 border-white/60 rounded-xl w-4/5 h-4/5 flex items-center justify-center">
                    <span className="text-white/70 text-[10px] font-bold tracking-widest uppercase">
                      Align label here
                    </span>
                  </div>
                </div>
              </div>
              <div className="flex gap-2 justify-center pt-1">
                <button
                  type="button"
                  onClick={capturePhoto}
                  className="rounded-xl bg-forest-800 px-5 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-forest-900 transition-all flex items-center gap-1.5"
                >
                  <span className="text-base">📸</span> Capture Photo
                </button>
                <button
                  type="button"
                  onClick={stopCamera}
                  className="rounded-xl border border-gray-200 bg-white px-4 py-2.5 text-xs font-semibold text-gray-600 hover:bg-gray-50 transition-all"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          {/* Captured photo preview */}
          {!cameraActive && preview && (
            <div className="w-full space-y-2">
              <img src={preview} alt="Captured label" className="max-h-56 w-full rounded-xl object-contain shadow-xs" />
              <div className="flex gap-2 justify-center">
                <button
                  type="button"
                  onClick={retake}
                  className="rounded-xl border border-forest-200 bg-white px-4 py-2 text-xs font-semibold text-forest-700 hover:bg-forest-50 transition-all"
                >
                  🔄 Retake
                </button>
                <span className="self-center text-[11px] text-forest-700 font-semibold">✅ Photo captured</span>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── Product Name ── */}
      <div className="mt-4">
        <label className="block text-xs font-bold text-forest-800 mb-1" htmlFor="pname">
          Product Name (Optional)
        </label>
        <input
          id="pname"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Balaji Wafers / Kurkure / Marie Gold"
          className="w-full rounded-xl border border-forest-200 bg-white px-3.5 py-2.5 text-xs text-ink focus:border-forest-600 focus:outline-hidden focus:ring-1 focus:ring-forest-600"
        />
      </div>

      {/* ── Analyze Button ── */}
      <button
        type="button"
        disabled={!file || busy}
        onClick={() => file && onAnalyze(file, false, name, false)}
        className="mt-4 w-full rounded-xl bg-forest-800 px-4 py-3 text-xs sm:text-sm font-bold text-white shadow-md hover:bg-forest-900 disabled:cursor-not-allowed disabled:opacity-50 transition-all hover:scale-[1.01]"
      >
        {busy ? "Analyzing Food Label…" : "Scan & Analyze Label"}
      </button>

      {/* ── Camera Info Tooltip ── */}
      {mode === "camera" && (
        <p className="mt-2 text-center text-[10px] text-forest-600">
          Camera feed stays local — photos are never uploaded without your action.
        </p>
      )}
    </div>
  );
}
